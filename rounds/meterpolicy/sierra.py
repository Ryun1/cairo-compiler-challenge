"""Decode the pinned class format and follow Sierra branch and user-function edges.

This independent reader only handles the measured 64-bit compiler format. It
accepts trusted compiler output. It does not replace Sierra validation.
"""

from collections import deque

P = 2**251 + 17 * 2**192 + 1
VERSION = (1, 10, 0, 2, 22, 0)
FALL = 2**64 - 1
KINDS = {"EXTERNAL", "L1_HANDLER", "CONSTRUCTOR"}


def require(test):
    if not test:
        raise ValueError("unsupported Sierra encoding")


def unpack(encoded):
    require(len(encoded) <= 100_000)
    data = [int(v, 16) for v in encoded]
    require(all(0 <= v < P for v in data) and tuple(data[:6]) == VERSION)
    count, padding = data[6:8]
    step = count + padding
    require(0 < count < len(data) - 8 and step == 1 << max(8, (count - 1).bit_length()))
    book = data[8 : 8 + count]
    require(len(set(book)) == count)
    size = data[8 + count]
    stream = data[9 + count :]
    per = 251 // (step.bit_length() - 1)
    require(0 < size <= 1_000_000 and len(stream) == (size + per - 1) // per)
    words = []
    for w in stream:
        for _ in range(min(per, size - len(words))):
            w, k = divmod(w, step)
            require(k < count)
            words.append(book[k])
        require(w == 0)
    require(len(words) == size and list(dict.fromkeys(words)) == book)
    return words


def parse(contract):
    words = unpack(contract["sierra_program"])
    i = 0

    def word():
        nonlocal i
        require(i < len(words))
        i += 1
        return words[i - 1]

    def vector(n=None):
        if n is None:
            n = word()
        require(n <= len(words) - i)
        return [word() for _ in range(n)]

    def symbol():
        n = word()
        require(0 < n < 2**248)
        name = n.to_bytes((n.bit_length() + 7) // 8, "big").decode("ascii")
        require(name.isidentifier())
        return name

    def count():
        n = word()
        require(n <= len(words) - i)
        return range(n)

    def args(n):
        require(2 * n <= len(words) - i)
        pairs = [(word(), word()) for _ in range(n)]
        require(all(k <= 5 for k, _ in pairs))
        return pairs

    for _ in count():
        symbol()
        meta = word()
        flags = meta >> 128
        require(flags == 0 or 2**63 <= flags <= 2**63 + 15)
        args(meta % (2**128))
    libs = [(symbol(), args(word())) for _ in count()]
    statements = []
    for pc in count():
        tag = word()
        require(tag in (0, 1))
        if tag:
            vector()
            statements.append((None, []))
            continue
        k = word()
        require(k < len(libs))
        vector()
        branches = []
        for _ in count():
            to = word()
            branches.append(pc + 1 if to == FALL else to)
            vector()
        statements.append((k, branches))
    entries = []
    for _ in count():
        params = vector()
        vector()
        vector(len(params))
        entries.append(word())
    require(i == len(words) and entries and entries[0] == 0)
    require(entries == sorted(set(entries)) and entries[-1] < len(statements))
    table = contract["entry_points_by_type"]
    require(set(table) == KINDS)
    roots = [e["function_idx"] for k in table for e in table[k]]
    require(roots and all(type(r) is int and 0 <= r < len(entries) for r in roots))
    return libs, statements, entries, sorted(set(roots))


def graph(contract):
    libs, statements, entries, roots = parse(contract)
    intervals = list(zip(entries, entries[1:] + [len(statements)], strict=True))
    seen = set()
    active = deque((root, entries[root], [root]) for root in roots)
    paths = {}
    events = []
    while active:
        f, pc, path = active.popleft()
        start, end = intervals[f]
        require(start <= pc < end)
        if pc in seen:
            continue
        seen.add(pc)
        paths.setdefault(f, path)
        call, targets = statements[pc]
        if call is None:
            continue
        active.extend((f, to, path) for to in targets)
        name, args = libs[call]
        events.append((pc, name))
        for tag, g in args:
            require(tag != 4)
            if tag == 3:
                require(g < len(entries))
                # Overapproximate all user function dependencies, including coupons.
                active.append((g, entries[g], path + [g]))
    return {
        "roots": roots,
        "paths": paths,
        "entries": entries,
        "visited": len(seen),
        "statements": len(statements),
        "events": sorted(events),
    }
