"""Keep one helper and one typed caller per module, with the same transactions as the bulk run."""

import argparse
import gzip
import json
import tempfile
from pathlib import Path

from business import samples
from compile_invoices import ORDER, TEMP, scan
from replay_deals import encode, expected
from scenarios import HERE, MODES, WIDTHS, cases, source

# isort: split
from corpus import hash_of, require
from execute import Call, P, Root
from plan import BOOL

OUTPUT = HERE / "helpers.json.gz"
DEALS = {d.kind: d for d in cases() if d.incoming and d.kind in ("mark", "net")}


def single(kind, w, mode):
    rates = source(w, mode).split("mod rates {", 1)[1]
    return DEALS[kind].cairo(w) + "\nmod rates {" + rates.replace("\n    \n", "\n\n")


def targets():
    return {
        f"{kind}_{w}_{mode}": single(kind, w, mode)
        for kind in DEALS
        for w in WIDTHS
        for mode in MODES
    }


def order():
    return [f"{kind}_{w}_{mode}" for mode in ORDER for w in WIDTHS for kind in DEALS]


def confirm(d):
    require(d["build"]["commit"] == scan.TARGET[1], "pin")
    require(
        d["sources"] == targets() and d["images"].keys() == targets().keys(),
        "source coverage",
    )
    for kind in DEALS:
        require(
            (HERE / (kind + ".cairo")).read_text() == single(kind, 128, "default"),
            "isolated source drift",
        )
    require(
        d["receipts"] == [[k, hash_of(d["images"][k])] for k in order()],
        "unstable images",
    )


def build():
    tree = scan.capture.WORK / scan.TARGET[0]
    TEMP.mkdir(exist_ok=True)
    d = {
        "machine": scan.capture.host(),
        "build": scan.snapshot(tree),
        "sources": targets(),
        "images": {},
        "receipts": [],
    }
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        root = Path(tmp)
        driver = root / "driver"
        d["libraries"] = scan.assembler(tree, driver)
        for k in order():
            raw = scan.collect.compile_one(tree, driver, root, k, d["sources"][k])
            require(d["images"].setdefault(k, raw) == raw, "conflicting pair")
            d["receipts"].append([k, hash_of(raw)])
        require(d["build"] == scan.snapshot(tree), "compiler drift")
    confirm(d)
    return d


def verify(d):
    confirm(d)
    for w in WIDTHS:
        for kind, deal in DEALS.items():
            stats = []
            for mode in MODES:
                image = d["images"][f"{kind}_{w}_{mode}"]
                entry = Root(image)
                required = [f"i{w}", *([f"i{w // 2}"] * 4), *([f"u{w // 2}"] * 4), BOOL]
                require(
                    entry.args == required and entry.result == [f"i{w}"] * 4,
                    "wrong layout",
                )
                counts = []
                calls = []
                for j, row in enumerate(samples(w)):
                    want = encode(expected(deal, w, row))
                    vm = Call(entry, row)
                    require(vm.run() == want, "wrong isolated result")
                    counts.append((vm.steps, len(vm.checks)))
                    if j == 0:
                        calls = [
                            pc for pc in vm.visited if entry.code[pc].flags == 4356
                        ]
                        require(
                            Call(entry, row, P - 1).run() == want,
                            "nonbinary discrepancy",
                        )
                stats.append(
                    (
                        len(image["words"]),
                        len(calls),
                        *counts[0],
                        sum(v[0] for v in counts),
                    )
                )
            print(w, kind, stats, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--record", action="store_true")
    group.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    if args.record:
        data = build()
        verify(data)
        with OUTPUT.open("xb") as out:
            out.write(
                gzip.compress(
                    json.dumps(data, sort_keys=True, separators=(",", ":")).encode(),
                    mtime=0,
                )
            )
    else:
        data = json.loads(gzip.decompress(OUTPUT.read_bytes()))
        verify(data)
    if args.rebuild:
        fresh = build()
        for k in data.keys() - {"machine"}:
            require(fresh[k] == data[k], "rebuild drift " + k)
