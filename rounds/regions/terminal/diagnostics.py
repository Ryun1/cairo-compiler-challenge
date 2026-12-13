"""Byte-exact diagnostics checks before canonicalizing the temporary source prefix."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "relationindex"))
from traffic import cli
import edits

TREES = {"A": "relationindex", "B": "terminal"}
CASES = {
    "empty": ("ok", "pub fn f() {}"),
    "alias": ("ok", """
pub fn pair(x: felt252, y: felt252) -> (Option<felt252>, Option<felt252>) {
    let value = Option::Some(x);
    let Some(z): Option<u16> = y.try_into() else {
        return (value, Option::Some(x));
    };
    (value, Option::Some(z.into()))
}
"""),
    "repeated": ("ok", """
pub fn pair(x: felt252, y: felt252) -> (Option<felt252>, Option<felt252>) {
    let Some(z): Option<u16> = y.try_into() else {
        return (Option::Some(x), Option::Some(x));
    };
    (Option::Some(x), Option::Some(z.into()))
}
"""),
    "tracked": ("ok", """
pub fn consume(x: u32, y: u32) -> Result<u32, u32> {
    let a = array![x,y];
    let mut xs = a.span();
    let Some(u) = xs.pop_front() else { return Result::Err(9); };
    let Some(v) = xs.pop_front() else { return Result::Err(10); };
    Result::Ok(*u + *v)
}
"""),
    "branch_join": ("ok", """
pub fn price(x: felt252, base: u32) -> u32 {
    let amount: Option<u32> = x.try_into();
    let fee = match amount { Option::Some(n) => n, Option::None => 10 };
    fee + base
}
"""),
    "unused": ("warning", "pub fn f(x: u32) -> u32 { let unused = x + 1; x }"),
    "bad_branch": ("error", """
pub fn parse(mut xs: Span<felt252>) -> Result<u32, u32> {
    let Some(x) = xs.pop_front() else { return Result::Err(true); };
    Result::Ok((*x).try_into().unwrap())
}
"""),
    "ownership": ("error", """
pub fn f(xs: Array<u32>) -> (Array<u32>, Array<u32>) { (xs, xs) }
"""),
    "duplicate": ("error", "pub fn f() {}\npub fn f() {}"),
    "malformed": ("error", "pub fn f(x: felt252) -> u8 { let Some(v) = x.try_into() else { 0 }; v"),
}


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def capture(binary, tree, source, out, mode):
    out.unlink(missing_ok=True)
    proc = subprocess.run([binary, "-s", "-i", mode, source, out], cwd=tree,
                          capture_output=True, env=cli.ENV, timeout=150)
    return dict(code=proc.returncode, stdout=proc.stdout.decode(), stderr=proc.stderr.decode(),
                sierra=cli.digest(out) if out.exists() else None)


def measure(path, pins, names=TREES):
    binaries = {k: cli.WORK / name / "target/release/cairo-compile" for k, name in names.items()}
    def pair():
        return {k: cli.digest(binary) for k, binary in binaries.items()}
    runs = {}
    assert pair() == {k: r["cli"] for k, r in pins["revisions"].items()}
    with tempfile.TemporaryDirectory(dir=cli.WORK) as folder:
        source = Path(folder) / "input.cairo"
        out = Path(folder) / "input.sierra"
        for name, (_, text) in CASES.items():
            source.write_text(text)
            for mode in ("default", "avoid"):
                captures = [capture(binaries[k], cli.WORK / names[k], source, out, mode)
                            for k in "ABBA"]
                # The same absolute source path is used across all four invocations.
                assert all(row == captures[0] for row in captures), (name, mode, captures)
                row = captures[0]
                for channel in ("stdout", "stderr"):
                    row[channel] = row[channel].replace(folder, "<tmp>")
                runs[name + "/" + mode] = dict(source=sha(text), **row)
                print(name, mode, row["code"], row["stderr"][:52], flush=True)
        data = dict(script=cli.digest(Path(__file__)), order="ABBA", clis=pair(), runs=runs)
    with path.open("x") as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write("\n")


def check(path, pins):
    data = edits.read(path)
    assert data["script"] == cli.digest(Path(__file__))
    assert data["order"] == "ABBA"
    assert data["clis"] == {k: row["cli"] for k, row in pins["revisions"].items()}
    assert len(data["runs"]) == 2 * len(CASES)
    for case, (kind, text) in CASES.items():
        for mode in ("default", "avoid"):
            row = data["runs"][case + "/" + mode]
            assert row["source"] == sha(text)
            assert row["stdout"] == ""
            assert row["code"] in (0, 1)
            assert bool(row["sierra"]) == (row["code"] == 0)
            if kind == "ok":
                assert row["code"] == 0
            elif kind == "warning":
                assert "warning" in row["stderr"].lower()
            else:
                assert row["code"] == 1 and "error" in row["stderr"].lower()


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    folder = Path(sys.argv[1])
    meta = edits.read(folder / "release" / "manifest.json")
    measure(folder / "diagnostics.json", meta)
    check(folder / "diagnostics.json", meta)
