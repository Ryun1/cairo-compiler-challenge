"""Check deliberate changes to observable outcomes in the dead-unit corpus."""

import json

from check_units import HERE, controls, image, load, quotes

# isort: split
from compare_user import responses
from layouts import Module, ensure


def test():
    records = load(HERE / "observations.json.gz")
    data = load(HERE / "programs.json.gz")
    iface = Module(image(data, "B", "observed"))
    calls = [*controls(), *quotes()]
    lines = records["runs"]["B"]["observed"].splitlines()
    methods = set()
    count = 0
    for i, (line, job) in enumerate(zip(lines, calls, strict=True)):
        signature = iface.function("observed::observed::" + job["method"])
        budget = 10**9
        value, _ = responses(signature, budget, line, i)
        ensure(value == job["expect"], "changed evidence")
        method = job["method"]
        head = " ".join(line.split()[:7]) + " "
        if "panic" in value:
            [code] = value["panic"]
            # The panic tag alone must not make different payloads equivalent.
            replacement = str(code + 1)
        elif method in ("record", "effect", "net"):
            if not value["ok"]:
                continue
            # Drop exactly one emitted record, preserving the array type.
            raw = json.loads(line.split()[7])
            shift = 2 if method == "net" else 1
            replacement = json.dumps(raw[:-shift], separators=(",", ":"))
        elif method in ("shared", "independent"):
            a, b = value["ok"]
            replacement = f"{a ^ 1} {b}"
        else:
            replacement = str(value["ok"] ^ 1)
        bad, _ = responses(signature, budget, head + replacement, i)
        ensure(bad != job["expect"], "altered observation accepted")
        count += 1
        methods.add(method)
    ensure(len(methods) == 7, "missing control")
    print(count, "distinct altered typed outcomes across", len(methods), "methods")


if __name__ == "__main__":
    test()
