"""Compile the production helpers and their differential tests, then inject faults."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from run import HERE, PINS, TREES, WORK, revision


def cases(tree):
    src = tree / "crates/cairo-lang-lowering/src"
    facts = (src / "optimizations/const_folding/array_facts.rs").read_text()
    inline = (src / "inline/mod.rs").read_text()
    helper = inline[inline.index("fn split_call<T>"):inline.index("/// Inner function for applying inlining.")]
    tests = (src / "inline/test.rs").read_text()
    tail = helper + "\nmod test {\n#[test]\n" + tests[tests.index("fn split_every_call_schedule()"):] + "\n}\n"
    yield "facts", facts
    yield "tail", tail
    changes = [
        (facts, "no_fork", "if view.end == self.buffers", "if view.end <= self.buffers"),
        (facts, "wrong_origin", "view.start..view.end", "0..view.end"),
        (facts, "hidden_suffix", "view.start..view.end", "view.start.."),
        (facts, "short_extension", "end: view.end + 1", "end: view.end"),
        (facts, "wrong_fork", "Window { buffer, start: 0, end }", "Window { buffer: buffer - 1, start: 0, end }"),
        (facts, "front_value", "self.elements(view).first()", "self.elements(view).last()"),
        (facts, "back_value", "self.elements(view).last()", "self.elements(view).first()"),
        (facts, "front_cursor", "start: view.start + 1", "start: view.start"),
        (facts, "back_cursor", "end: view.end - 1", "end: view.end"),
        (tail, "miss_call", "statements.pop();", "let _ = statements.last();"),
        (tail, "extra_prefix", "take(index)", "take(index + 1)"),
        (tail, "lose_successor", "suffix.next();", "suffix.next(); suffix.next();"),
        (tail, "repeat_call", ".skip(1)", ".skip(0)"),
        (tail, "discard_last", "suffix.next();", "suffix.next_back();"),
        # With one pending item, draining the current call also preserves that item.
        (tail, "equivalent_threshold", "suffix.len() > 0", "suffix.len() > 1"),
    ]
    for code, name, source, change in changes:
        assert code.count(source) == 1, name
        yield name, code.replace(source, change)


def run(tree):
    variants = dict(cases(tree))
    with TemporaryDirectory(dir=WORK / "elisionrun") as d:
        folder = Path(d)
        main, exe = folder / "checks.rs", folder / "checks"
        main.write_text("\n".join(f"mod {name} {{\n{part}\n}}" for name, part in variants.items()))
        cmd = ["rustc", "--edition=2024", "-Ccodegen-units=1", "-Coverflow-checks=yes",
               "--test", "-Dwarnings", main, "-o", exe]
        subprocess.run(cmd, cwd=tree, timeout=180, check=True)
        report = {}
        for name, part in variants.items():
            trial = subprocess.run([exe, "--test-threads", "1", name + "::"], cwd=tree,
                                   timeout=30, capture_output=True, text=True)
            tests = [line.split()[1] for line in trial.stdout.splitlines() if line.startswith("test ")
                     and line.endswith(" FAILED")]
            if name in ("facts", "tail", "equivalent_threshold"):
                assert trial.returncode == 0 and not tests and "passed" in trial.stdout
            else:
                assert trial.returncode == 101 and tests, (name, trial.stdout)
            report[name] = dict(code=sha256(part.encode()).hexdigest(), failed=tests)
        return report


if __name__ == "__main__":
    assert __debug__ and revision(TREES["C"])["commit"] == PINS["C"]
    report = run(TREES["C"])
    with (HERE / "mutations.json").open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")
