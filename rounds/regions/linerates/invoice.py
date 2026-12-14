"""Recompute the test ledger in integers, check final balances and dispatch costs."""
import re

import contract
from measure import verify


def totals():
    source=(contract.ROOT/"lib.cairo").read_text()
    pattern=r"run\((\d+), (\d+), (\d+), (\d+), u256 \{ low: (\d+), high: (\d+) \}\);"
    cases=re.findall(pattern,source)
    assert len(cases)==source.count("#[test]")==6
    bound=1<<128
    for vector in cases:
        count,amount,total,bps,low,high=map(int,vector)
        balance=256*bound
        for units in range(1,count+1):
            charge=amount*units//total
            discount=charge*bps//10000
            assert 0<=discount<=charge<bound
            balance-=charge-discount
        assert 0<=balance==low+bound*high


def check(billing,versions,machine,load,qualify):
    totals()
    for arm,tools in zip("AB",("control_links","links")):
        info=billing["revisions"][arm]
        qualify.paired.graph(info,versions[arm])
        assert info["binary"]==versions[arm]["binary"]
        assert info["driver"]==load(tools)["classes"]["driver"]
    assert machine==billing["machine"]
    contract.review(billing)
    deltas=qualify.summary(verify(billing["trials"][1]))
    print("Dispatch deltas",deltas)
    return deltas
