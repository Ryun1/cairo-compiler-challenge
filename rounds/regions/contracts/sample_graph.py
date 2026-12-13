"""Inspect Darwin sample call graphs. A stack contributes only once per category."""
from collections import Counter
from pathlib import Path
import re
import subprocess
import sys

FILT = "/opt/homebrew/opt/llvm/bin/llvm-cxxfilt"
LINE = re.compile(r"^([^0-9]*)(\d+) (.*)$")
IDLE = re.compile(r"psynch_cvwait|__ulock_wait|_pthread_cond_wait|semaphore_wait|"
                  r"__semwait_signal|nanosleep|mach_msg|__workq_kernreturn")
APP = re.compile(r"^<?(cairo_lang_[a-z_]+)::")


def stack_counts(path):
    text = path.read_text().split("Call graph:\n",1)[1].split("Total number in stack",1)[0]
    nodes = []
    symbols = {}
    for line in text.splitlines():
        if not line:
            continue
        prefix, samples, rest = LINE.match(line).groups()
        sym = rest.split("  (in ", 1)[0].split(" ", 1)[0]
        assert len(prefix) % 2 == 0
        nodes.append(((len(prefix)-4)//2, int(samples), sym))
        if sym.startswith("_R"):
            symbols[sym] = None
    out = subprocess.check_output([FILT, "--no-strip-underscore"], text=True,
                                  input="\n".join(symbols)+"\n")
    mapping = dict(zip(symbols, out.splitlines(), strict=True))
    stack = []
    pending = []
    total = 0
    calls = Counter()
    def finish():
        count = pending.pop()
        assert count >= 0
        if count:
            calls[tuple(stack)] += count
        stack.pop()
    for depth, count, sym in nodes:
        while len(stack) > depth:
            finish()
        assert len(stack) == depth
        if not depth:
            total += count
        else:
            pending[-1] -= count
        stack.append(mapping.get(sym,sym))
        pending.append(count)
    while stack:
        finish()
    assert sum(calls.values()) == total
    return calls


def inspect(path):
    calls = stack_counts(path)
    top, broad, near, incl = (Counter() for _ in range(4))
    for stack,n in calls.items():
        if any(IDLE.search(f) for f in stack):
            continue
        top[stack[-1]] += n
        frames = [f for f in stack if APP.match(f)]
        if frames:
            near[frames[-1]] += n
        for f in set(frames):
            incl[f] += n
        for k in {APP.match(f)[1] for f in frames}:
            broad[k] += n
    print(path, "all", sum(calls.values()), "selected", sum(top.values()))
    for name,group,size in [("broad", broad, 9), ("incl", incl, 23), ("near",near,18), ("top",top,10)]:
        print(name)
        for k,n in group.most_common(size):
            print(n,k[:120])


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        inspect(Path(arg))
