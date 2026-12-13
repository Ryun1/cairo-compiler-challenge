"""Compare generated-loop variants against the single-operation branch."""
import argparse
import json
from pathlib import Path
import subprocess

from measure import HERE, WORK, ENV, PROJECT, digest, host, parse, revision, verify


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--candidate", default="chains")
    parser.add_argument("--mixed", action="store_true")
    parser.add_argument("--guards", action="store_true")
    parser.add_argument("--baseline", default="candidate")
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Choose a fresh file")
    trees = {"A": WORK / args.baseline, "B": WORK / args.candidate}
    tools = {arm: tree/"target/release/cairo-test" for arm, tree in trees.items()}
    def pins():
        return {arm: dict(**revision(tree), binary=digest(tools[arm])) for arm, tree in trees.items()}
    initial = pins()
    cases = [(5, ["-s", HERE/"chains.cairo"]), (6, ["-s", HERE/"fees.cairo"])]
    files = ["chains.cairo", "fees.cairo", "Chains.lean"]
    proof = "Chains.lean"
    if args.mixed:
        cases.append((5, ["-s", HERE/"mixed.cairo"]))
        files.extend(["mixed.cairo", "Mixed.lean"])
        proof = "Mixed.lean"
    if args.guards:
        cases.append((5, ["-s", HERE/"guards.cairo"]))
        files.extend(["guards.cairo", "Guards.lean"])
        proof = "Guards.lean"
    if args.full:
        cases.append((87, ["--starknet", PROJECT]))
    samples = []
    for arm in "ABBA":
        results = {}
        for count, flags in cases:
            text = subprocess.check_output([tools[arm], "--print-resource-usage", *flags],
                                           cwd=trees[arm], env=ENV, text=True)
            results.update(parse(text, count))
        samples.append(dict(arm=arm, vm=results))
    if pins() != initial:
        raise ValueError("Build changed")
    data = dict(machine=host(), revisions=initial, samples=samples,
                inputs={f:digest(HERE/f) for f in files},
                proof=subprocess.check_output(["lean","-DwarningAsError=true",HERE/proof], text=True))
    with args.output.open("x") as out:
        json.dump(data, out, indent=2, sort_keys=True)
        out.write("\n")
    for change in verify(data):
        print(*change)


if __name__ == "__main__":
    main()
