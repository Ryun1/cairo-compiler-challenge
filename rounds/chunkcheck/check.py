"""Differential execution, witness perturbation and modified-word tests."""

import hashlib
import itertools
import json
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

from machine import Image, Invalid, Machine, P, U, W, require
from reference import OOG, minimum, predict

HERE = Path(__file__).resolve().parent
IMAGES = HERE.parent / "blocks/images.json"
STATS = HERE / "counts.json"
MAX_GAS = 10**9


def rejected(action, expected):
    try:
        action()
    except Invalid as error:
        require(str(error) in expected, "unexpected rejection: " + str(error))
    else:
        raise ValueError("mutation accepted")


def replay(raw, a, b, k):
    image = Image(raw)
    bound = 1 << b
    top = (1 << a) - 1
    stats = Counter()
    visited = set()
    addresses = set()
    rng = random.Random(9177 + 1000 * a + 10 * b + k)

    def one(terms, seed, gas=MAX_GAS, **opts):
        machine = Machine(image, terms, seed, gas, **opts)
        result = machine.run()
        expected = predict(a, b, k, terms, seed, gas)
        require(result == expected, "oracle mismatch")
        stats["runs"] += 1
        stats["steps"] += machine.steps
        stats["rc"] += len(result.checks)
        stats["pops"] += result.reads
        stats["complete"] += sum(item[-1] for item in result.groups)
        stats["partial"] += sum(not item[-1] for item in result.groups)
        stats[
            "denied" if result.value == OOG and result.tag == "panic" else result.tag
        ] += 1
        visited.update(machine.visited)
        addresses.update(machine.witnesses)
        return machine, result

    def challenge(terms, seed, gas):
        machine, r = one(terms, seed, gas)
        for j, (_, tag) in enumerate(machine.witnesses):
            if tag == "AllocSegment":
                continue
            edits = ["flip"] if tag.startswith("Test") else ["x", "y", "compensate"]
            for edit in edits:
                bad = Machine(image, terms, seed, gas, fault=(j, edit))
                rejected(bad.run, {"failed RC", "inconsistent memory"})
                stats["bad_" + edit] += 1
        for flag in (2, P - 1, lambda _: rng.randrange(1, P)):
            _, out = one(terms, seed, gas, truth=flag, origin=1234, rc=91)
            require(out == r, "nonzero flag changed behavior")
            stats["nonbinary"] += 1

    # Every remainder, the last full group and both neighboring lengths.
    for n in (*range(52), 63, 64, 65, 96, 97, 127, 128, 129, 255, 256, 257):
        terms = [rng.randrange(top + 1) for _ in range(n)]
        one(terms, 0)
        # Force the hot path with exact and near-exact upper bounds.
        if n and (n - 1) * top < bound:
            terms[0] = 0
            seed = bound - 1 - (n - 1) * top
            need = minimum(b, k, n)
            for g in (need - 1, need, need + 1):
                _, actual = one(terms, seed, g)
                require((actual.tag == "ok") == (g >= need), "wrong admission budget")
                stats["threshold"] += 1
            if n > 1:
                one([0] * n, seed + 1)
        if n and n * top < bound:
            one([top] * n, bound - n * top - 1)
            one([top] * n, bound - n * top)
        one([0] * n, bound - 1)
    # For every sequential debit, force the relevant stop if reachable.
    # Earlier prepayments can cover later debits even at their minimum.
    cases = [
        ([], 7),
        ([top], bound - 1),
        ([1] * 18, bound - 17),
        ([0] * 9, bound - 1),
        ([1] * (2 * k + 4), 37),
        ([2] * (3 * k + 1), 1),
    ]
    for terms, seed in cases:
        _, full = one(terms, seed)
        challenge(terms, seed, MAX_GAS)
        challenge(terms, seed, U - 1)
        largest = 0
        for index, (debit, gas, *_) in enumerate(full.debits):
            required = MAX_GAS - gas + debit
            if required <= largest:
                stats["covered_by_prepayment"] += 1
                continue
            largest = required
            _, denied = one(terms, seed, required - 1)
            require(
                denied.value == OOG
                and denied.tag == "panic"
                and len(denied.debits) == index + 1,
                "different denial",
            )
            for g in (required, required + 1):
                _, ok = one(terms, seed, g)
                require(
                    len(ok.debits) > index + 1 or ok.tag == "ok" or ok.value != OOG,
                    "same denial",
                )
            last = len(denied.debits) - 1
            if last in (0, 1, 2, len(full.debits) - 1):
                challenge(terms, seed, required - 1)
            stats["debits"] += 1
    diagnostics(image, stats, a, b, k)
    stats["sites"] = len(visited)
    stats["hint_sites"] = len(addresses)
    stats["instructions"] = len(image.code)
    if k > 1:
        mutations(image, raw, a, b, k, stats, visited)
    return stats


def diagnostics(image, stats, a, b, k):
    # Sparse address calculations only. Deny admission before a second
    # read. No claim that these host segments can be constructed.
    bound = 1 << b
    for n in (2**32 - 1, U - 1):
        for seed in (0, bound - 1):
            vm = Machine(image, [0], seed, 3890, length=n, origin=0)
            r = vm.run()
            hot = seed + (n - 1) * ((1 << a) - 1) < bound
            gas = (1040 if b == 128 else 670) if hot else 0
            rc_before = (5 if b == 128 else 6) if hot else 7
            require(
                r.tag == "panic" and r.value == OOG and r.reads == 1, "high distance"
            )
            require(
                r.debits[-1][1:] == (gas, rc_before, 1, n, seed), "sparse guard state"
            )
            stats["sparse"] += 1

    # Reversed endpoints are outside the typed claim. Their field distance
    # must not enable a grouped pop, even when a first word is supplied.
    reversed_span = Machine(image, [0], 1, 3890, length=P - 1)
    r = reversed_span.run()
    require(
        r.value == OOG
        and not r.groups
        and r.reads == 1
        and len(r.checks) == 6
        and r.debits[-1][2:] == (5, 1, -1, 1),
        "reversed span reached hot code",
    )
    stats["reversed"] += 1
    # The source assumption is essential: the raw load has no uN check.
    # An out-of-type element can cross the ABI unchecked.
    wrong = [1 << a]
    rejected(lambda: predict(a, b, k, wrong, 0, MAX_GAS), {"invalid typed input"})
    raw = Machine(image, wrong, 0, MAX_GAS).run()
    require(raw.tag == "ok" and raw.value == wrong[0], "expected typed ABI dependency")
    stats["untyped"] += 1

    # Exact last possible temporary (cursor + width), then one beyond.
    good = Machine(image, [0], 0, MAX_GAS, origin=U - k - 2)
    require(good.run().tag == "ok", "last valid address")
    at_limit = Machine(image, [0], 0, MAX_GAS, origin=U - k - 1)
    if k == 1:
        require(at_limit.run().tag == "ok", "scalar address boundary")
    else:
        rejected(at_limit.run, {"unrepresentable address"})
    stats["address_limit"] += 1


def mutations(image, raw, a, b, k, stats, visited):
    # Infer only the interval from the recorded debit sites, then perturb
    # each real word in it. No generated replacement sequence or assembler.
    _, lo, hi, _ = [
        pc for pc, (tag, *_) in image.hints.items() if tag == "TestLessThanOrEqual"
    ]
    region = {pc for pc in image.code if lo <= pc < hi}
    require(region <= visited, "unexercised chunk instruction")
    stats["chunk_sites"] += len(region)
    seq = [2 * i + 1 for i in range(2 * k + 4)]
    probes = [(seq, 50, MAX_GAS), (seq, 50, 3890), (seq[:2], 50, MAX_GAS)]
    tests = [(*args, predict(a, b, k, *args)) for args in probes]

    def detect(words):
        try:
            candidate = Image(dict(raw, words=words))
        except Invalid:
            return "decode"
        for terms, s, g, exp in tests:
            try:
                result = Machine(candidate, terms, s, g).run()
            except Invalid:
                return "execution"
            if result != exp:
                return "different"
        raise ValueError("unobserved word edit")

    for pos in range(lo, hi):
        words = image.words.copy()
        words[pos] += 1
        stats["word_" + detect(words)] += 1

    # Change both sides of a withdrawal and the corresponding hint.
    # A plain sum comparison cannot see this coherent change to pricing.
    w = image.words.copy()
    debit = 1440 + 200 * k
    for old, new in ((debit, debit + 1), (W - debit, W - debit - 1)):
        [pos] = [pc + 1 for pc in region if image.code[pc].imm == old]
        w[pos] = new
    token = "value: " + str(debit) + " }"
    require(raw["hints"].count(token) == 1, "ambiguous charge")
    changed = raw["hints"].replace(token, "value: " + str(debit + 1) + " }")
    other = Image({"words": w, "hints": changed})
    terms, s, g, expected = tests[0]
    outcome = Machine(other, terms, s, g).run()
    require(
        outcome.tag == expected.tag == "ok"
        and outcome.value == expected.value
        and outcome.gas + len(expected.groups) == expected.gas
        and outcome.checks != expected.checks,
        "unobserved coordinated edit",
    )
    stats["coordinated"] += 1

    # Valid instruction targets remain valid. Redirect the complete group
    # or the short-span edge at a real alternate header. Both affect the
    # observed execution even if the final sum remains equal.
    transfers = {
        pc: pc + image.code[pc].imm for pc in region if image.code[pc].flags == 263
    }
    [back] = [pc for pc, dest in transfers.items() if dest == lo]
    [partial] = [
        pc
        for pc, dest in transfers.items()
        if back < dest < hi and image.code[dest].flags != 4356
    ]
    for site, target in ((back, hi), (partial, hi)):
        words = image.words.copy()
        words[site + 1] = target - site
        result = detect(words)
        require(result != "decode", "retarget not executable")
        stats["retarget_" + result] += 1

    # A wrong load with the right address segment, repeated early or late.
    loads = [pc for pc in region if image.code[pc].flags == 18432]
    require(len(loads) == k, "incomplete load coverage")
    for pc in loads:
        w = image.words.copy()
        w[pc] += (-1 if image.code[pc].rhs else 1) << 32
        require(detect(w) == "execution", "bad load escaped address monitor")
        stats["wrong_index"] += 1


def main(write):
    proof = HERE / "Funding.lean"
    proof_result = subprocess.check_output(
        ["lean", "-j2", "-M2200", "-DwarningAsError=true", proof], text=True
    )
    require(
        "sorryAx" not in proof_result and "Checked.Chunks.cliff" in proof_result,
        "missing theorem",
    )
    data = json.loads(IMAGES.read_text())
    require(
        data["pins"]["commit"] == "9811ed653fac3a98ef816c6b08707f728ed977ab",
        "revision drift",
    )
    require(data["order"] == [1, 8, 16, 16, 8, 1], "capture order")
    signatures = [
        hashlib.sha256(
            json.dumps(data["cases"][str(k)], sort_keys=True).encode()
        ).hexdigest()
        for k in data["order"]
    ]
    require(signatures == data["digests"], "unstable or edited image")
    stats = {}
    total = Counter()
    for a, b in itertools.combinations((8, 16, 32, 64, 128), 2):
        name = f"sum{a}_{b}"
        for k in (1, 8, 16):
            out = replay(data["cases"][str(k)][name], a, b, k)
            total.update(out)
            stats[f"{name}_{k}"] = out
        print(name, "passed", flush=True)
    print(dict(sorted(total.items())))
    report = {
        "images_sha256": hashlib.sha256(IMAGES.read_bytes()).hexdigest(),
        "totals": total,
        "images": stats,
    }
    if write:
        with STATS.open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2)
            stream.write("\n")
    else:
        require(json.loads(STATS.read_text()) == report, "count drift")


if __name__ == "__main__":
    main(sys.argv[1:] == ["--record"])
