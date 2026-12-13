"""Cross-check nested joins, typed operations and loop chains on the fork variants."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import tempfile

from campaign import PRIME, write
from measure import ENV, WORK, digest, diff, host, parse, revision

TREES = ["previous", "candidate", "chains", "typed"]


def source(seed):
    rng = random.Random(seed)
    code = ["use core::num::traits::WideMul;"]
    for k in range(4):
        width = rng.choice([8, 16, 32, 64])
        narrow = rng.choice([8, 16, 32])
        bound = 2**narrow
        sentinel = rng.choice([0, 1, bound-1, bound, bound+1])
        x, y = rng.randrange(256), rng.randrange(2**width)
        args = [rng.randrange(PRIME) for _ in range(5)]
        ops = [(rng.choice("+-*"), rng.choice([False, True])) for _ in range(4)]
        expr = "a"
        for (op, swap), name in zip(ops, "bcde"):
            l, r = (name, expr) if swap else (expr, name)
            expr = f"({l} {op} {r})"
        mutable = k == 1
        extra = " + a * b" if k == 2 else ""
        change = "if i == 2 { e += 1; continue; }" if mutable else ""
        stop = "if i == 5 { return acc; }" if k == 3 else ""
        count = rng.choice([0, 1, 2, 5, 8, 17, 129])

        def result(n):
            values = args.copy()
            acc = 0
            for i in range(n):
                if mutable and i == 2:
                    values[-1] = (values[-1] + 1) % PRIME
                    continue
                if k == 3 and i == 5:
                    break
                v = values[0]
                for (op, swap), rhs in zip(ops, values[1:]):
                    a, b = (rhs, v) if swap else (v, rhs)
                    v = {"+": a+b, "-": a-b, "*": a*b}[op] % PRIME
                acc = (acc + v + (values[0]*values[1] if extra else 0)) % PRIME
            return acc

        def option(n):
            return f"Some({n})" if n < bound else "None"

        denom = rng.randrange(1, PRIME)
        q = args[0] * pow(denom, -1, PRIME) % PRIME
        l, r = rng.randrange(2**width), rng.randrange(2**width)
        params = ", ".join(map(str, args))
        code.append(f"""
#[inline(never)]
fn narrow_{k}(a: u8, b: u{width}, compact: bool, special: bool) -> Option<u{narrow}> {{
    let raw: u128 = if special {{ {sentinel} }} else if compact {{ a.into() }} else {{ b.into() }};
    raw.try_into()
}}
#[inline(never)]
fn chain_{k}(a: felt252, b: felt252, c: felt252, d: felt252, {"mut " if mutable else ""}e: felt252, count: u32) -> felt252 {{
    let mut acc = 0;
    for i in 0..count {{
        {change}
        {stop}
        acc += {expr}{extra};
    }};
    acc
}}
#[inline(never)]
fn ops_{k}(x: u{width}, y: u{width}, a: felt252, b: NonZero<felt252>) -> (u{2*width}, u{2*width}, felt252, felt252) {{
    (x.wide_mul(y), y.wide_mul(x), core::felt252_div(a,b), core::felt252_div(a,b))
}}
#[test]
fn range_{k}() {{
    assert!(narrow_{k}({x}, {y}, true, true) == {option(sentinel)});
    assert!(narrow_{k}({x}, {y}, true, false) == {option(x)});
    assert!(narrow_{k}({x}, {y}, false, false) == {option(y)});
}}
#[test]
fn typed_{k}() {{
    assert!(ops_{k}({l}, {r}, {args[0]}, {denom}.try_into().unwrap()) == ({l*r}, {l*r}, {q}, {q}));
}}
#[test]
fn batch_{k}() {{
    assert!(chain_{k}({params}, {count}) == {result(count)});
}}
""".replace("for i in", "for _ in" if not mutable and not stop else "for i in"))
    return "\n".join(code)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seeds", type=int, required=True)
    parser.add_argument("--trees", nargs="+", default=TREES)
    args = parser.parse_args()
    folder = args.folder.resolve()
    folder.mkdir(parents=True)
    binaries = {name: WORK/name/"target/release/cairo-test" for name in args.trees}

    def pins():
        return dict(trees={k:dict(**revision(WORK/k), binary=digest(v)) for k,v in binaries.items()},
                    generator=digest(Path(__file__)))
    initial = pins()
    write(folder/"manifest.json", dict(**initial, seeds=args.seeds, machine=host()))
    with tempfile.TemporaryDirectory(dir=folder) as tmp, (folder/"samples.jsonl").open("x") as out:
        for seed in range(args.seeds):
            if (folder/"STOP").exists() or (seed % 32 == 0 and initial != pins()):
                raise RuntimeError("Interrupted or build changed")
            path = Path(tmp)/"stress.cairo"
            path.write_text(source(seed))
            data = {}
            try:
                for name in args.trees[::1 if seed % 2 == 0 else -1]:
                    run = subprocess.run([binaries[name], "--print-resource-usage", "-s", path],
                        cwd=WORK/name, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        timeout=120, text=True)
                    run.check_returncode()
                    data[name] = parse(run.stdout, 12)
                for name in args.trees[1:]:
                    list(diff(data[args.trees[0]], data[name]))
            except Exception:
                (folder/"failure.cairo").write_text(source(seed))
                (folder/"failure.log").write_text(f"{seed} {name}\n" + run.stdout)
                raise
            out.write(json.dumps(dict(seed=seed, sha256=digest(path), vm=data), sort_keys=True)+"\n")
            out.flush()
            if seed % 32 == 0:
                print(seed, flush=True)
    if initial != pins():
        raise RuntimeError("Build changed")
    print("complete", args.seeds, flush=True)


if __name__ == "__main__":
    main()
