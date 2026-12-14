"""Interleaved release counters, contracts and artifacts for strided readers."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import cases

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "windows"))
import capture_windows as capture
import score
from score import ENV, WORK, digest, sha256

sys.path.insert(0, str(HERE.parent / "groupcheck"))
import linker

TREES = {"A": WORK / "equinox", "B": WORK / "elisionrun/strides"}
DENY = ("array_snapshot_pop_front", "struct_construct")
COUNT = {
    "reader": 14,
    "guards": 12,
    "feed": 10,
    "matrix": len(cases.KINDS) * sum(len(list(cases.cases(w))) for w in cases.WIDTHS),
}


def sources():
    names = (
        "benchmark.py",
        "cases.py",
        "reader.cairo",
        "guards.cairo",
        "dispatcher.cairo",
        "trial.cairo",
        "../groupcheck/driver.rs",
        "../groupcheck/linker.py",
        "../windows/capture_windows.py",
        "../identity/program.rs",
        "../identity/assemble.rs",
        "../identity/emit.py",
        "../translation/capture.py",
    )
    with patch.object(score, "HERE", HERE):
        feed = score.contract()
    return (
        {n: digest(HERE / n) for n in names}
        | {"../windows/" + n: h for n, h in score.sources().items()}
        | {
            "feed": sha256(feed.encode()).hexdigest(),
            "matrix": sha256(cases.source().encode()).hexdigest(),
            "frames": sha256(cases.frames().encode()).hexdigest(),
        }
    )


def focused():
    hashes = sources()
    with (
        patch.object(score, "HERE", HERE),
        patch.object(score, "matrix", cases),
        patch.object(score, "COUNT", COUNT),
        patch.object(score, "sources", lambda: hashes),
    ):
        return score.collect(TREES)


def graph(tree, programs):
    template = (linker.HERE / "driver.rs").read_text()
    text = template.replace(
        '("pre", LoweringStage::PreOptimizations)',
        '("body", LoweringStage::PostBaseline)',
    )
    text = text.replace('!name.contains("{loop#")', 'name.starts_with("core::")')
    assert text != template
    with TemporaryDirectory(dir=WORK / "elisionrun") as tmp:
        folder = Path(tmp)
        (folder / "driver.rs").write_text(text)
        driver = folder / "graph"
        with (
            patch.object(linker, "TREE", tree),
            patch.object(linker, "RELEASE", tree / "target/release"),
            patch.object(linker, "HERE", folder),
        ):
            libs = linker.driver(driver)
        units = {}
        for name, source in programs.items():
            file = folder / f"{name}.cairo"
            file.write_text(source)
            result = subprocess.run(
                [driver, "1", file],
                cwd=tree,
                env=ENV,
                capture_output=True,
                check=True,
                text=True,
                timeout=120,
            )
            # Unit IDs are interned identifiers. Canonicalize them by source path.
            graphs = {}
            for unit in result.stderr.split("UNIT ")[1:]:
                header, body = unit.split("\n", 1)
                _, stage, title = header.split(" ", 2)
                if (stage == "body" and title.endswith("::{loop#0}")) or (
                    stage == "mono"
                    and title.startswith(f"{name}::{name}::")
                    and "{" not in title
                ):
                    assert title not in graphs
                    graphs[title] = body
            assert graphs
            units[name] = graphs
        return {
            "scripts": sha256(text.encode()).hexdigest(),
            "libs": libs,
            "units": units,
        }


def emit(arm):
    tree = TREES[arm]
    with (
        patch.object(capture, "HERE", HERE),
        patch.object(capture, "matrix", cases),
        patch.object(capture, "ALLOW", DENY),
    ):
        result = capture.collect(tree)
    result["graph"] = graph(
        tree,
        {
            "trial": (HERE / "trial.cairo").read_text(),
            "frames": cases.frames(),
            "orders": (HERE / "reader.cairo").read_text().partition("fn offers(")[0],
        },
    )
    assert result["revision"] == score.pins({arm: tree})[arm]
    return result


if __name__ == "__main__":
    if not __debug__:
        sys.exit("run without -O")
    task, name = sys.argv[1:]
    dest = Path(name)
    assert not dest.exists()
    data = focused() if task == "results" else emit(task)
    with dest.open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
