"""Replay both retained parameter-specialization comparisons."""

import argparse
import json
from collections import Counter, defaultdict

import edges
import entries
from proofs import prove
from routing import Image, require
from stress_frames import mutations, test_pair


def study(rebuild):
    inputs = entries.receipts()
    pc = json.loads(entries.ENTRY_FILE.read_text())
    require(pc["inputs"] == entries.bind(), "image fingerprint")
    extra = json.loads(edges.SNAP.read_text())
    edges.verify(extra)
    if rebuild:
        require(entries.mappings(inputs) == pc, "retained image entry mismatch")
        fresh = edges.build()
        for field in (
            "inputs",
            "deps",
            "programs",
            "samples",
            "functions",
            "revisions",
        ):
            require(fresh[field] == extra[field], "rebuild mismatch: " + field)
    for data, maps in ((inputs, pc["functions"]), (extra, extra["functions"])):
        for key in data["programs"]["A"]:
            a, b = [
                Image(key, data["programs"][arm][key], maps[arm][key], arm == "B")
                for arm in "AB"
            ]
            a.compare(b)
            yield key, a, b, maps["B"][key]


def review(rebuild=False):
    rows = list(study(rebuild))
    total = Counter()
    groups = defaultdict(Counter)
    for key, a, b, pcs in rows:
        for role in ("apply", "terms", "original"):
            if role not in b.blocks:
                continue
            counts, sample, positions = test_pair(a, b, role)
            total.update(counts)
            category = (
                "wide"
                if role != "apply"
                else b.kind
                if b.partial
                else "pure"
                if b.variant
                else "control"
            )
            groups[category].update(counts)
            if role == "apply":
                print(
                    key,
                    "words",
                    (len(a.words), len(b.words)),
                    "sample",
                    sample,
                    "failure positions",
                    sorted(positions),
                    flush=True,
                )
                if b.variant:
                    total.update(mutations(key, b, pcs))
    total.update(prove((key, a, b) for key, a, b, _ in rows))
    for key, counts in sorted(groups.items()):
        print(key, dict(sorted(counts.items())))
    print("total", dict(sorted(total.items())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    review(parser.parse_args().rebuild)
