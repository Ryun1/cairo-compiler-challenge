"""Record public method calls or recheck the stored interpreter transcripts."""

import argparse
import json
import tempfile
from pathlib import Path

from compare_user import digest, execute, load, store, summarize, verify
from host_runner import HERE, capture, link
from inputs_user import LEFT, suite
from vectors_user import vectors

# isort: split
from compiled_pair import Compilation
from layouts import ensure
from source_pair import check_images, compile_pair


def live(data, requests, compiler):
    with tempfile.TemporaryDirectory(dir=capture.WORK) as t:
        exe = Path(t) / "interpreter"
        info = link(compiler.resolve(), exe)
        info["executable"] = capture.digest(exe)
        return execute(data, requests, exe, info)


def new_bundle(config, directory, left, right, with_words):
    spec = json.loads(config.read_text())
    programs = {
        name: (config.parent / path).read_text()
        for name, path in spec["programs"].items()
    }
    ensure(programs and spec["cases"], "empty manifest")

    def pin(path):
        return str(path.resolve()), capture.revision(path.resolve())["commit"]

    directory.mkdir(parents=True, exist_ok=False)
    output = directory / "programs.json.gz"
    if with_words:
        data = Compilation(pin(left), pin(right), programs, output).build()
    else:
        data = compile_pair(left, right, programs)
        store(output, data)
    return data, spec["cases"]


def archived(directory):
    if directory == HERE:
        return suite().read(), vectors()
    path = directory / "programs.json.gz"
    data = load(path)
    left, right = (("", data["revisions"][k]["commit"]) for k in "AB")
    if data.get("capture") == "cli":
        check_images(data)
    else:
        Compilation(left, right, data["inputs"], path).verify(data)
    return data, load(directory / "observations.json.gz")["requests"]


def report(data, rows, ident=None):
    if ident:
        [(_, _, a, b)] = [r for r in rows if r[0]["id"] == ident]
        return {"id": ident, "baseline": a, "candidate": b}
    return {
        "compilers": {k: v["commit"] for k, v in data["revisions"].items()},
        "calls": len(rows),
        "oracle_calls": sum("expect" in r[0] for r in rows),
        **(
            {
                "words": {
                    m: [len(data["programs"][k][m]["words"]) for k in "AB"]
                    for m in data["inputs"]
                }
            }
            if data.get("capture") != "cli"
            else {}
        ),
        "resources": summarize(rows),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest="command", required=True)
    build = actions.add_parser("prepare", help="save a reusable baseline runner")
    build.add_argument("--baseline", type=Path, required=True)
    build.add_argument("--runner-dir", type=Path, required=True)
    compare = actions.add_parser(
        "compare", help="compile and run a new vector manifest"
    )
    compare.add_argument("manifest", type=Path)
    compare.add_argument(
        "--with-words",
        action="store_true",
        help="link both release assemblers to include word counts",
    )
    compare.add_argument("--runner-dir", type=Path)
    compare.add_argument("--bundle", type=Path, required=True)
    compare.add_argument("--baseline", type=Path, required=True)
    compare.add_argument("--candidate", type=Path, required=True)
    for name, help_text in (
        ("check", "validate archived evidence offline"),
        ("rerun", "execute archived Sierra again"),
    ):
        sub = actions.add_parser(name, help=help_text)
        sub.add_argument("--bundle", type=Path, default=HERE)
        sub.add_argument("--id", help="display one call's resources")
        if name == "rerun":
            sub.add_argument("--runner-dir", type=Path)
            sub.add_argument("--baseline", type=Path, default=capture.WORK / LEFT[0])
    args = cli.parse_args()
    if args.command == "prepare":
        target = args.runner_dir.resolve()
        target.mkdir(parents=True, exist_ok=False)
        info = link(args.baseline.resolve(), target / "runner")
        info["executable"] = capture.digest(target / "runner")
        (target / "receipt.json").write_text(json.dumps(info, sort_keys=True))
        return
    directory = args.bundle.resolve()
    out = directory / "observations.json.gz"
    if args.command == "compare":
        data, requests = new_bundle(
            args.manifest, directory, args.baseline, args.candidate, args.with_words
        )
    else:
        data, requests = archived(directory)
    if args.command == "check":
        result = load(out)
    else:
        if args.runner_dir:
            cache = args.runner_dir.resolve()
            result = execute(
                data,
                requests,
                cache / "runner",
                json.loads((cache / "receipt.json").read_text()),
            )
        else:
            result = live(data, requests, args.baseline)
        if out.exists():
            previous = load(out)
            list(verify(data, requests, previous))
            ensure(
                digest(result["runs"]) == digest(previous["runs"]),
                "live execution drift",
            )
        else:
            # Preserve negative evidence even when the comparison later fails.
            store(out, result)
    rows = list(verify(data, requests, result))
    print(
        json.dumps(
            report(data, rows, getattr(args, "id", None)), sort_keys=True, indent=2
        )
    )


if __name__ == "__main__":
    main()
