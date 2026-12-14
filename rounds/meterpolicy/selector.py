"""Guard local class selection with independently stored reference pins.

The default requires exact reference bytes. The optional mode is a
research guard on these pinned compiler outputs only. It cannot prove
gas-insensitive behavior for arbitrary Cairo.
"""

import json
from bisect import bisect_right
from dataclasses import dataclass
from hashlib import sha256

from sierra import graph

# Closed vocabulary of measured pure classes. Calls and branch targets
# are checked transitively. Extra operations trigger reference selection.
SAFE = frozenset(
    [
        "array_append",
        "array_len",
        "array_new",
        "array_slice",
        "array_snapshot_pop_front",
        "bool_not_impl",
        "branch_align",
        "const_as_immediate",
        "disable_ap_tracking",
        "downcast",
        "drop",
        "dup",
        "enable_ap_tracking",
        "enum_init",
        "enum_match_v2",
        "function_call",
        "jump",
        "redeposit_gas",
        "rename",
        "revoke_ap_tracking",
        "snapshot_take",
        "store_temp",
        "struct_construct",
        "struct_deconstruct",
        "u128_is_zero",
        "u128s_from_felt252",
        "u32_eq",
        "u32_overflowing_sub",
        "u32_to_felt252",
        "u32_try_from_felt252",
        "u64_try_from_felt252",
        "unbox",
    ]
)


@dataclass(frozen=True)
class Choice:
    artifact: bytes
    reason: str


def digest(raw):
    return sha256(raw).hexdigest()


def assess(class_data):
    data = graph(class_data)
    entries = data["entries"]
    events = dict(data["events"])
    roots = data["roots"]
    # Only the fixed initial wrapper withdrawal is covered by the
    # successful-execution assumption for these generated classes.
    prologues = set()
    for root in roots:
        pc = entries[root]
        if (events.get(pc), events.get(pc + 1), events.get(pc + 2)) != (
            "revoke_ap_tracking",
            "withdraw_gas",
            "branch_align",
        ):
            raise ValueError("unrecognized wrapper")
        prologues.add(pc + 1)
    reports = []
    for pc, name in data["events"]:
        if name in SAFE or pc in prologues:
            continue
        caller = bisect_right(entries, pc) - 1
        reports.append({"op": name, "statement": pc, "chain": data["paths"][caller]})
    return {
        "roots": roots,
        "reachable": data["visited"],
        "statements": data["statements"],
        "witnesses": reports,
    }


def interface(data):
    return (
        data["abi"],
        data["contract_class_version"],
        {
            k: [e["selector"] for e in v]
            for k, v in data["entry_points_by_type"].items()
        },
    )


def select(
    reference, candidate, *, reference_sha256, candidate_sha256, allow_cost_change=False
):
    # Pins must be supplied independently, never recomputed by the caller
    # from the artifacts about to be selected.
    if digest(reference) != reference_sha256:
        raise ValueError("reference pin mismatch")
    if digest(candidate) != candidate_sha256:
        return Choice(reference, "candidate pin mismatch")
    if allow_cost_change is not True:
        return Choice(reference, "exact replay")
    try:
        a, b = map(json.loads, (reference, candidate))
        if interface(a) != interface(b):
            return Choice(reference, "incompatible interface")
        reports = [assess(x) for x in (a, b)]
    except (
        ValueError,
        IndexError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
        RecursionError,
    ):
        return Choice(reference, "unsupported class")
    if any(report["witnesses"] for report in reports):
        return Choice(reference, "meter observation or unknown operation")
    return Choice(candidate, "explicit cost-change mode")
