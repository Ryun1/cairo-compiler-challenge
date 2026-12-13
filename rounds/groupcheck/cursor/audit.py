"""Check stability and list the full impact, including changes to existing examples."""

import hashlib
import json

from run import HERE, digest, fingerprint, programs, report


def check(data, candidate):
    expected = {
        "A": "c4c01eb97f153816e31eaa8d4cbc4b36dc5f440a",
        "B": candidate,
    }
    if any(data["revisions"][key]["commit"] != rev for key, rev in expected.items()):
        raise ValueError("revision drift")
    inputs = {k: hashlib.sha256(s.encode()).hexdigest() for k, s in programs().items()}
    inputs["driver"] = digest(HERE.parents[1] / "batching/execute.rs")
    if data["inputs"] != inputs:
        raise ValueError("source drift")
    groups = data["programs"]
    rows = [
        {"arm": a, "level": k, "sha256": fingerprint(groups[k][a])}
        for k in "124"
        for a in "ABBA"
    ]
    if data["samples"] != rows:
        raise ValueError("unstable sample")
    default = groups["1"]["A"]["vm"]
    if len(default) != 120 or sum("adjacent_" in name for name in default) != 12:
        raise ValueError("incomplete sample")
    for name in default:
        for k in "24":
            if (
                any(label in name for label in ("indexed_", "iterated_", "streaming_"))
                and groups[k]["A"]["vm"][name] != groups[k]["B"]["vm"][name]
            ):
                raise ValueError("canonical span changed")
    report(data)


def verify():
    old = json.loads((HERE / "result.json").read_text())
    guard = json.loads((HERE / "parser.json").read_text())
    check(old, "a564b1231c59d6523057c95a3920a8665475917f")
    check(guard, "d04323296e7eb7bf4abdd87df436d45926ddef2b")
    for k in "124":
        original = old["programs"][k]
        revised = guard["programs"][k]
        if original["A"] != revised["A"]:
            raise ValueError("control drift")
        if original["A"]["sizes"]["broad"] != revised["B"]["sizes"]["broad"]:
            raise ValueError("changed broad statements")
        if original["B"]["sizes"]["mixed"] != revised["B"]["sizes"]["mixed"]:
            raise ValueError("changed mixed statements")
        for name, metrics in revised["B"]["vm"].items():
            reference = "B" if "adjacent_" in name else "A"
            if metrics != original[reference]["vm"][name]:
                raise ValueError("unintended change to " + name)


if __name__ == "__main__":
    verify()
