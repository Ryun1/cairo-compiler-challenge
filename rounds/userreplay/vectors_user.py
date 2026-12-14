"""Independent host arithmetic, including fault precedence and typed collection returns."""

import hashlib
import struct
from itertools import product
from random import Random

from layouts import P

MAX = (1 << 128) - 1


def panic(message):
    return {"panic": [int.from_bytes(message.encode("ascii"), "big")]}


def transfer(source, destination, quantity):
    if source < quantity:
        return {"ok": None}
    if destination + quantity > MAX:
        return panic("u128_add Overflow")
    return {"ok": [source - quantity, destination + quantity]}


def process(words):
    result = []
    for pos in range(0, len(words), 3):
        row = words[pos : pos + 3]
        if len(row) != 3 or max(row) > MAX:
            return panic("invalid transfer")
        change = transfer(*row)
        if "panic" in change:
            return change
        if change["ok"] is not None:
            result.append(change["ok"])
    return {"ok": result}


def bill(rows, limit):
    paid = []
    running = 0
    for triple in rows:
        paid.append(min(triple))
        running += paid[-1]
        if running > MAX:
            return panic("u128_add Overflow")
        if running > limit:
            return panic("budget")
    return {"ok": [paid, running]}


def vectors():
    rows = []

    def add(module, method, args, answer, label):
        rows.append(
            {
                "module": module,
                "method": method,
                "id": f"{method}.{label}",
                "args": args,
                "expect": answer,
            }
        )

    edge = [0, 1, 2, (1 << 64) + 7, MAX - 1, MAX]
    for i, tx in enumerate(product(edge, repeat=3)):
        add("consumer", "apply_transfer", [list(tx)], transfer(*tx), i)

    payloads = [
        [],
        [0],
        [1, 2],
        [10, 2, 1, 10],
        [1, MAX, 1, 0],
        [MAX, 0, MAX],
        [2, MAX, 3],
        [MAX + 1, 0, 0],
        [1, 2, 1, 3, MAX + 1, 0],
        [1, 2, MAX + 1],
        [1, 2, 1, 3, 4],
        [0, 7, 1, 2, 4, 2, 5, 0, 5],
    ]
    for n in (32, 64, 96, 256):
        payloads.append([word for i in range(n) for word in (i, 7, 32)])
    for i, payload in enumerate(payloads):
        add("consumer", "process", [payload], process(payload), i)

    random = Random(92401)
    values = [0, 1, 12288, 12289, 12290, (1 << 32) - 1] + [
        random.randrange(1 << 32) for _ in range(128)
    ]
    for i, x in enumerate(values):
        add("division", "reduce", [x], {"ok": list(divmod(x, 12289))}, i)

    for n in (0, 1, 2, 3, 7, 32, 64, 128, 256, 512):
        values = [1, 1]
        while len(values) < n:
            values.append((values[-1] + values[-2]) % P)
        add("fib_array", "fib", [n], {"ok": [values, values[-1], len(values)]}, n)

    for j, words in enumerate(
        ([0] * 8, [(1 << 32) - 1] * 8, [random.randrange(1 << 32) for _ in range(8)])
    ):
        for n in (0, 1, 2, 8, 64):
            block = struct.pack("<8I", *words)
            for _ in range(n):
                block = hashlib.blake2s(block).digest()
            add(
                "hash",
                "hash_chain",
                [words, n],
                {"ok": list(struct.unpack("<8I", block))},
                f"{j}.{n}",
            )

    # The first row may exceed the configured budget. Its error takes
    # precedence over an arithmetic overflow on a later row.
    overflow = [[MAX, MAX, MAX], [1, 2, 3]]
    for limit in (0, MAX):
        add(
            "invoice",
            "bill",
            [overflow, limit],
            bill(overflow, limit),
            "overflow." + str(limit),
        )
    signed = [-(1 << 63), -1, 0, 1, (1 << 63) - 1]
    for n in (0, 1, 2, 8, 32, 96, 125, 256, 512, 1024):
        prices = [
            [(i * 29 + 1) % 137, (i * 43 + 1) % 151, (i + 1) % 73] for i in range(n)
        ]
        exact = sum(map(min, prices))
        add("invoice", "bill", [prices, exact], bill(prices, exact), f"full.{n}")
        if n:
            add(
                "invoice",
                "bill",
                [prices, exact - 1],
                bill(prices, exact - 1),
                f"limited.{n}",
            )
        changes = [list(t) for t in product(signed, repeat=3)][:n]
        while len(changes) < n:
            changes.append([random.randrange(-(1 << 63), 1 << 63) for _ in range(3)])
        posted = [[t[0], sorted(t)[1]] for t in changes]
        add("invoice", "post", [changes], {"ok": posted}, n)
    return rows
