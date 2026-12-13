"""Expanded source inventory and strict image comparison, with reversible ID renaming."""

import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "relationcheck"))
import collect

# isort: split
from routing import declarations, require

RECORDS = (
    "signedcheck/programs",
    "signedjoincheck/programs",
    "signedmulcheck/programs",
    "wideproductcheck/programs",
    "wideproductcheck/tail",
    "signedparams/images",
    "signedparamscheck/edges",
    "signedreturncheck/images",
    "relationcheck/images",
    "linearmulcheck/images",
    "endpointtranslation/images",
    "residualcheck/images",
    "driftcheck/images",
)
RECEIPT = HERE / "comparison.json"
TEMP = collect.capture.WORK / "assemblycheckrun"
DECL = re.compile(r"^(?:(?:type|libfunc) )?\[(\d+)\](?: = |@F\d+\()", re.MULTILINE)
IDENT = re.compile(r"\[(\d+)\]")


def hash_of(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Case:
    suite: str
    key: str
    source: str
    old: dict

    @property
    def ref(self):
        return self.suite + ":" + self.key

    @property
    def digest(self):
        return hash_of((self.key, self.source))


def inventory():
    cases = {}
    inputs = {}
    entries = "signedparamscheck/entries"

    def load(name):
        path = HERE.parent / (name + ".json")
        inputs[name] = collect.capture.digest(path)
        return json.loads(path.read_text())

    legacy = load(entries)["functions"]["B"]
    for suite in RECORDS:
        d = load(suite)
        sources = d.get("sources", d["inputs"])
        images = d["programs"]["B"]
        require(images.keys() == sources.keys(), "source coverage")
        for k, src in sources.items():
            image = images[k]
            if suite == "signedparams/images":
                image = dict(image, entries=legacy[k])
            if "functions" in d:
                image = dict(image, entries=d["functions"]["B"][k])
            c = Case(suite, k, src, image)
            require(c.ref not in cases, "duplicate source key")
            cases[c.ref] = c
    require(len(cases) == 631, "missing comparison")
    return inputs, cases


def classes(cases):
    by = {}
    for ref, c in cases.items():
        by.setdefault(c.digest, []).append(ref)
    require(len(by) == 566, "source grouping drift")
    return by


def ids(raw):
    # Never touch parameter slots, SSA slots, numeric constants, branch
    # labels or arbitrary substrings. Only declared global numeric IDs
    # may change, via a bijection preserving each declaration position.
    names = DECL.findall(raw["sierra"])
    require(names and len(names) == len(set(names)), "duplicate declarations")
    require(min(map(int, names)) > 65535, "unexpected ID namespace")
    declared = set(names)
    require(
        all(int(n) <= 65535 or n in declared for n in IDENT.findall(raw["sierra"])),
        "unknown global ID",
    )
    return names


def rename(raw, changes):
    old = ids(raw)
    mapping = {old[int(index)]: str(n) for index, n in changes}
    require(
        len(mapping) == len(changes) and all(int(v) > 65535 for v in mapping.values()),
        "invalid rename",
    )
    names = [mapping.get(name, name) for name in old]
    require(len(names) == len(set(names)), "noninjective rename")

    def replace(m):
        return "[" + mapping.get(m[1], m[1]) + "]"

    new = IDENT.sub(replace, raw["sierra"])
    entries = [[int(mapping.get(str(i), i)), s, p] for i, s, p in raw["entries"]]
    return dict(raw, sierra=new, entries=entries)


def pack(raw, candidate):
    if raw == candidate:
        return {}
    if not all(raw[k] == candidate[k] for k in ("words", "hints", "casm")):
        return None
    a, b = ids(raw), ids(candidate)
    if len(a) != len(b):
        return None
    changes = [[i, int(y)] for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
    if changes and rename(raw, changes) == candidate:
        return {"rename": changes}
    return None


def typed(raw):
    entries = raw["entries"]
    functions = list(declarations(raw["sierra"], entries))
    require(functions and len(functions) == len(entries), "empty entry table")
    return [
        (i[2], args, result)
        for i, (args, result, _) in zip(entries, functions, strict=True)
    ]


def relation(raw, candidate):
    if raw == candidate:
        return "same"
    if pack(raw, candidate) is not None:
        return "renumbered"
    if (
        raw["words"] == candidate["words"]
        and raw["hints"] == candidate["hints"]
        and typed(raw) == typed(candidate)
    ):
        return "same_machine"
    return "changed"
