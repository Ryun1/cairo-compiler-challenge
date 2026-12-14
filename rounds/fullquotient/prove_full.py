"""Reconstruct the three placements and check the two integrated images."""

import argparse
import gzip
import hashlib
import json
import tempfile
from collections import deque
from pathlib import Path

import pool
from pool import HERE, ROOT, base

# isort: split
import verify
from locate import locate, render
from snapshot import require
from verify_dynamic import check_proof

PIN = "ee2a1894d5e4ef619b7fd48c17608e872b3b50c8530d61b3b8e73e80cc574c7d"
SELECTORS = {
    "staking": {
        "update_rewards_from_attestation_contract": 0x14A0077D4491FCE70D12B48355D4A095EAD38B4658C9EA2B1A34AF114F4165F,
        "update_rewards": 0x327679332C51F98CB92343F01B5B6D2AC31273F63451D6E51F97B6EC66B5B4F,
    },
    "pool": {
        "claim_rewards": 0x89C7B1CC4866E9E58D867CB66844BCC9C17CFDABB8AB640B05D2BC53EFC556,
        "get_pool_member_info_v1": 0xA0EC7D248E7CAC7AD635C76AE431955A3DED9D7D9DA3F80EE03C5C2383D9BF,
        "pool_member_info_v1": 0x2568AE59C943C8367EB5C7690BE688385A1100F8EE3D14DB8E693DEC9AEC585,
        "update_rewards_from_staking_contract": 0xC55C8211AE67404D0C939E3A09E23DADA9F82627BCB91DAD91532F5E8675A6,
    },
}
MUTATIONS = {
    "zeroBranch": (1, 0),
    "zeroPanic": (5, 0),
    "factor": (20, 32),
    "guardBias": (33, 0),
    "highCast": (46, 32),
    "shortDiv": (66, 16),
    "shortTail": (76, 32),
    "earlyCount": (128, 0),
    "longCap": (138, 0),
    "finalLimb": (169, 16),
    "successValue": (203, 32),
    "noneTag": (210, 0),
}


def artifacts():
    require(
        hashlib.sha256(base.ARTIFACT.read_bytes()).hexdigest() == verify.DIGEST,
        "staking bytes",
    )
    pub = base.read()
    require(hashlib.sha256(pool.TARGET.read_bytes()).hexdigest() == PIN, "pool bytes")
    new = json.loads(gzip.decompress(pool.TARGET.read_bytes()))
    require(
        new["libs"] == pub["results"]["staking"]["libs"]
        and new["version"] == pub["revision"],
        "release link",
    )
    require(
        new["source"] == hashlib.sha256((HERE / "pool.py").read_bytes()).hexdigest(),
        "capture script",
    )
    require(
        new["samples"] == [base.hash_of(new["result"])] * 2, "repeated release capture"
    )
    historical = (ROOT / "regions/fullratio/pool.json.gz").read_bytes()
    require(
        hashlib.sha256(historical).hexdigest()
        == "6213e022f6b9f7740d0b43ceb26303728bc5f58a0876669228f086ee503dd414",
        "old Pool bytes",
    )
    old = json.loads(gzip.decompress(historical))
    old_hash = json.loads((ROOT / "regions/fullratio/project.json").read_text())[
        "runs"
    ]["B"]["classes"][pool.PARAMS[1]]["hash"]
    require(old["result"]["hash"] == old_hash, "isolated class hash")
    return pub["results"]["staking"]["data"], new["result"], old["result"]


def rows(d, ids):
    words = [int(v, 16) for v in d["class"]["bytecode"]]
    sizes = d["class"]["bytecode_segment_lengths"]
    return {
        d["functions"][k][2]: words[
            d["functions"][k][2] : d["functions"][k][2] + sizes[k]
        ]
        for k in ids
    }


def relative(d, segments):
    hints = d["class"]["hints"]
    return {
        len(ws): [(pc - start, h) for pc, h in hints if start <= pc < start + len(ws)]
        for start, ws in segments.items()
    }


def routes(d, name, target):
    heads = {p: i for i, _, p in d["functions"]}
    adjacency = {i: set() for i in heads.values()}
    for _, pc, _, t in d["calls"]:
        src = max(p for p in heads if p <= pc)
        adjacency[heads[src]].add(t)
    parents = []
    for t in d["class"]["entry_points_by_type"]["EXTERNAL"]:
        entry = heads[t["offset"]]
        seen = set()
        queue = deque([entry])
        while queue:
            i = queue.popleft()
            if i not in seen:
                seen.add(i)
                queue.extend(adjacency[i])
        if target not in seen:
            continue
        updated = {**d, "entry": entry, "selector": t["selector"]}
        parents.append(locate(updated, target))
    require(
        {int(s.record["selector"], 16) for s in parents}
        == set(SELECTORS[name].values()),
        "external roots",
    )
    return parents


PRE = """import Relocate
open Release DigitImage Settle
set_option maxRecDepth 8192
set_option maxHeartbeats 5000000
"""


def source():
    staking, new, old = artifacts()
    isolated = rows(old, [90, 180, 214])
    historical = relative(old, isolated)
    literal = render(f"⟨{p},{render(v)}⟩" for p, v in isolated.items())
    text = [PRE, f"def historical : Image := ⟨{literal},[]⟩"]
    labels = set()
    for name, d, index in (("staking", staking, 396), ("pool", new, 180)):
        parents = routes(d, name, index)
        s = parents[0]
        require(relative(d, s.segments) == historical, "relative hints changed")
        pc = d["functions"][index][2]
        headers = render(f"({v.record['selector']},{v.header})" for v in parents)
        text.append(f"""
namespace {name}
def image : Image := {verify.image_text(s)}
def pc : Nat := {pc}
def paths : List (Nat × Header) := {headers}

theorem entire : DigitImage.Certified image pc paths :=
  certify _ _ _ (by decide +kernel) (by decide +kernel) (by decide +kernel)
#print axioms entire

theorem shifted : (relocated image).isSome ∧ relocated image=relocated historical :=
  by decide +kernel
#print axioms shifted

#eval show IO Unit from do
  unless (trials image).length=452 && audit image pc do
    throw (IO.userError "accepted mutation")
""")
        labels.update(name + "." + v for v in ("entire", "shifted"))
        for label, (offset, bit) in MUTATIONS.items():
            labels.add(f"{name}.{label}")
            text.append(f"""theorem {label} : recognized (change image (pc+{offset}) {bit}) pc=false :=
  by decide +kernel
#print axioms {label}""")
        for offset in (138, 158):
            label = f"embedded{offset}"
            labels.add(f"{name}.{label}")
            text.append(f"""theorem {label} : recognized (alterBound image (pc+{offset})) pc=false :=
  by decide +kernel
#print axioms {label}""")
        text.append("end " + name)
        print(name, pc, "paths", [a.path for a in parents], flush=True)
    return "\n".join(text) + "\n", labels


def foundation(root):
    verify.settle.foundation(root)
    check_proof(root, ROOT / "releaseproof/Route.lean", set())
    for name, labels in (
        ("Engine", ""),
        ("Terms214", ""),
        ("Digits214", "actual fail_early"),
        ("Exact214", "verified"),
        ("Scope214", "certify"),
        ("Relocate", ""),
    ):
        check_proof(
            root, HERE / (name + ".lean"), {"DigitImage." + v for v in labels.split()}
        )


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--emit", type=Path)
    p.add_argument(
        "--selectors",
        action="store_true",
        help="also verify human-readable names with PyCryptodome",
    )
    args = p.parse_args()
    if args.selectors:
        from Crypto.Hash import keccak

        for group in SELECTORS.values():
            for name, expected in group.items():
                h = keccak.new(digest_bits=256, data=name.encode()).digest()
                require(
                    int.from_bytes(h, "big") % (1 << 250) == expected,
                    "selector name mismatch",
                )
    data, names = source()
    print("module", hashlib.sha256(data.encode()).hexdigest(), flush=True)
    if args.emit:
        with args.emit.open("x") as out:
            out.write(data)
        return
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        foundation(root)
        module = root / "Bindings.lean"
        module.write_text(data)
        check_proof(root, module, names)
    print("accepted", len(names), "binding, relocation and fault theorems")


if __name__ == "__main__":
    run()
