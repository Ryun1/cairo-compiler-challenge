"""Exercise the class-size policy with real CLI invocations on signed argument layouts."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import contracts as sizes
from capture import ENV, WORK, digest, host, revision


def inputs():
    return {n: digest(Path(__file__).parent/n) for n in ("compact.py", "contracts.py", "images.py")}


def review(data, measured):
    assert data["local"] == inputs() and data["sources"] == sizes.sources() == measured["sources"]
    assert data["machine"] == measured["machine"]
    assert set(data["rows"]) == set(data["sources"])
    for case, row in data["rows"].items():
        a, b = (x[case] for x in measured["samples"][:2])
        for arm, rec in [("A", a), ("B", b)]:
            assert row[arm]["words"] == rec["sierra"]
        smaller = (b["sierra"] <= a["sierra"] and b["bytecode"] <= a["bytecode"]
                   and (b["sierra"], b["bytecode"]) != (a["sierra"], a["bytecode"]))
        chosen = "B" if smaller else "A"
        assert row["compact"] == row[chosen]
        if case == "width_128_narrow":
            assert row["limit"] == row["B"] and row["rejected"] == b["bytecode"]-1
        print(case, "selected", chosen, row["compact"]["words"])


def main(out, measured):
    trees = {"A": WORK/"spectrumimage", "B": WORK/"signedparamsimage"}
    tools = {a: t/"target/release/starknet-compile" for a,t in trees.items()}

    def pins():
        return {a: dict(**revision(t), cli=digest(tools[a])) for a,t in trees.items()}

    data = dict(local=inputs(), machine=host(), revisions=pins(), sources=sizes.sources(), rows={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        (root/"cairo_project.toml").write_text('[crate_roots]\nrates = "."\n[config.global]\nedition = "2024_07"\n')

        def run(arm, *flags, reject=False):
            proc = subprocess.run([tools[arm], *flags, root], cwd=trees[arm], env=ENV, text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
            if reject:
                assert proc.returncode == 1 and "Neither class fits" in proc.stderr, proc.stderr
                return int(flags[-1])
            if proc.returncode:
                raise ValueError(proc.stderr)
            result = json.loads(proc.stdout)
            fields = {k: result[k] for k in ("sierra_program", "entry_points_by_type", "contract_class_version", "abi")}
            return dict(words=len(fields["sierra_program"]),
                        sha256=hashlib.sha256(json.dumps(fields,sort_keys=True).encode()).hexdigest())

        for name, code in data["sources"].items():
            (root/"lib.cairo").write_text(code)
            row = data["rows"][name] = dict(A=run("A"), B=run("B"), compact=run("B","--optimize-class-size"))
            if name == "width_128_narrow":
                limit = measured["samples"][1][name]["bytecode"]
                row["limit"] = run("B","--max-casm-words",str(limit))
                row["rejected"] = run("B","--max-casm-words",str(limit-1),reject=True)
    assert pins() == data["revisions"]
    review(data,measured)
    with out.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    p = Path(sys.argv[1])
    main(p,json.loads((p.parent/"contracts.json").read_text()))
