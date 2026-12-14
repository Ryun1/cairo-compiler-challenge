"""Offline regression check. Never regenerate reference pins during selection."""

import json
from copy import deepcopy

import selector
from capture import CLASSES, PAIRS, PINS, ROOT, digest

if not __debug__:
    raise SystemExit("run without -O")
PINS_DIGEST = "bc7613814efa4eae5f19e5509feb4faf8db5e004c2177af97e9fa8c08d9af43a"
RECEIPTS_DIGEST = "7a18388a16bc6f928ef9fe8d6a8a2758a25abe6372a27182031db47785b9eedb"
WITNESSES = {
    # positions from independent inspection of the emitted statements
    "threshold": ([0, 3], [[268, 272], [247, 251]]),
    "derived": ([0, 3], [[226, 230], [247, 251]]),
    "direct": ([0], [[58, 63], [58, 63]]),
    "multi": ([1, 6], [[380, 384], [359, 363]]),
    "withdraw": ([0, 3], [[269], [248]]),
    "ordinary": ([], [[], []]),
}


def pinned(name, expected):
    path = ROOT / name
    assert digest(path) == expected
    return json.loads(path.read_bytes())


def classes(case):
    return tuple(
        (ROOT / "artifacts" / f"{case}-{arm}.json").read_bytes() for arm in PAIRS[case]
    )


def observations():
    record = pinned("receipts.json", RECEIPTS_DIGEST)
    assert record["fixtures"] == {p.name: digest(p) for p in ROOT.glob("*.cairo")}
    assert {arm: v["revision"] for arm, v in record["tools"].items()} == PINS
    for arm in PINS:
        for getter in ("get_available_gas", "get_unspent_gas"):
            assert (
                f"Libfunc {getter} is not allowed" in record["allowlist"][arm][getter]
            )
    mirror = ROOT / "mirror.jsonl"
    assert (
        digest(mirror)
        == "d24a3bb181dfe7ae251296e957b80945377f403304d38cae6a0d9ca64f7ccccc"
    )
    for case, line in zip(
        ("threshold", "derived"), mirror.read_text().splitlines(), strict=True
    ):
        plain, changed = PAIRS[case]
        outcome = json.loads(line)[case]
        assert outcome[plain]["panic"].startswith("0x0 ")
        assert outcome[changed]["result"] == "ok" and "panic" not in outcome[changed]
    tests = record["tests"]
    for case in ("threshold", "derived"):
        base, trial = PAIRS[case]
        for arm in (base, trial):
            rows = tests[case][arm]
            assert set(rows) == {"low", "high", "observe", "value"}
            for method, t in rows.items():
                assert t["syscalls"] == {"LibraryCall": 1}
                if arm == trial and method in ("observe", "value"):
                    assert t["result"] == "fail" and t["panic"].startswith("0x9 ")
                else:
                    assert t["result"] == "ok" and "panic" not in t
    for arm in PAIRS["ordinary"]:
        assert tests["ordinary"][arm]["observe"]["result"] == "ok"
    for method, expected in [("boundary", 0xED9EA), ("local", 0xEDE9A)]:
        assert tests["read"]["M"][method]["result"] == "ok"
        assert int(tests["read"]["N"][method]["panic"], 16) == expected + 540
    assert tests["observation"]["N"]["read"]["result"] == "ok"
    assert tests["observation"]["O"]["read"]["panic"] == '"977550"'


def decisions(pins):
    for case in CLASSES:
        a, b = classes(case)
        inputs = pins[case]
        assert selector.digest(a) == inputs["reference_sha256"]
        assert selector.digest(b) == inputs["candidate_sha256"] and a != b
        default = selector.select(a, b, **inputs)
        assert default.artifact == a and default.reason == "exact replay"
        assert selector.select(a, b, **inputs, allow_cost_change="false").artifact == a
        choice = selector.select(a, b, **inputs, allow_cost_change=True)
        if case == "ordinary":
            assert choice.artifact == b and choice.reason == "explicit cost-change mode"
        else:
            assert (
                choice.artifact == a
                and choice.reason == "meter observation or unknown operation"
            )
        chain, positions = WITNESSES[case]
        ops = (
            ["withdraw_gas"]
            if case == "withdraw"
            else ["gas_reserve_create", "gas_reserve_utilize"]
        )
        for raw, sites in zip((a, b), positions, strict=True):
            data = json.loads(raw)
            report = selector.assess(data)
            assert report["reachable"] == report["statements"]
            assert report["roots"] == ([0, 1] if case == "multi" else [0])
            assert report["witnesses"] == [
                {"op": op, "statement": pc, "chain": chain}
                for op, pc in zip(ops if sites else [], sites, strict=True)
            ]
            data.pop("sierra_program_debug_info")
            assert selector.assess(data) == report
            data["sierra_program_debug_info"] = {
                "libfunc_names": [[0, "get_unspent_gas"]]
            }
            assert selector.assess(data) == report


def mutations(pins):
    a, b = classes("ordinary")
    kwargs = dict(pins["ordinary"], allow_cost_change=True)
    try:
        selector.select(a + b" ", b, **kwargs)
    except ValueError as e:
        assert str(e) == "reference pin mismatch"
    else:
        raise AssertionError("mismatched reference accepted")
    stale = selector.select(a, b + b" ", **kwargs)
    assert stale.artifact == a and stale.reason == "candidate pin mismatch"

    # Deliberately pin synthetic mutations solely for testing deeper checks.
    def refused(data, reason, *, as_reference=False):
        changed = json.dumps(data).encode()
        if as_reference:
            args = dict(kwargs, reference_sha256=selector.digest(changed))
            left, right = changed, b
        else:
            args = dict(kwargs, candidate_sha256=selector.digest(changed))
            left, right = a, changed
        result = selector.select(left, right, **args)
        assert result.artifact == left and result.reason == reason, (
            result.reason,
            reason,
        )

    plain = json.loads(b)
    for value in (None, {}, [], {"abi": []}):
        refused(value, "unsupported class")
    for version in ("0x2", "-0x1", "bad"):
        data = deepcopy(plain)
        data["sierra_program"][0] = version
        refused(data, "unsupported class")
    for index in (-1, True, 1_000_000, 1):
        data = deepcopy(plain)
        data["entry_points_by_type"]["EXTERNAL"][0]["function_idx"] = index
        refused(data, "unsupported class")
    refused(
        dict(plain, sierra_program=plain["sierra_program"][:-1]), "unsupported class"
    )
    refused(dict(plain, abi=[]), "incompatible interface")
    data = deepcopy(plain)
    data["entry_points_by_type"]["EXTERNAL"][0]["selector"] = "0x0"
    refused(data, "incompatible interface")

    # Different modules produce qualified ABI names. Normalize the synthetic
    # ABI only after checking that the selectors and format already match.
    witness = json.loads(classes("threshold")[1])
    assert selector.interface(witness)[1:] == selector.interface(plain)[1:]
    witness["abi"] = plain["abi"]

    def symbol_id(name):
        return hex(int.from_bytes(name.encode(), "big"))

    reason = "meter observation or unknown operation"
    for op in (
        "gas_reserve_create",
        "get_available_gas",
        "get_unspent_gas",
        "future_op",
        "library_call_syscall",
    ):
        data = deepcopy(witness)
        words = data["sierra_program"]
        words[words.index(symbol_id("gas_reserve_create"))] = symbol_id(op)
        words[words.index(symbol_id("gas_reserve_utilize"))] = symbol_id(
            "bool_not_impl"
        )
        assert len(selector.assess(data)["witnesses"]) == 1
        assert selector.assess(data)["witnesses"][0]["op"] == op
        refused(data, reason)
        refused(data, reason, as_reference=True)


if __name__ == "__main__":
    observations()
    pins = pinned("reference-pins.json", PINS_DIGEST)
    decisions(pins)
    mutations(pins)
    print(
        "Verified pinned inputs, exact replay, 12 Sierra graphs, observer controls and mutations"
    )
