"""Independent oracles for idiomatic Cairo, with test scaffolding included in both arms."""
from collections import Counter
from itertools import accumulate
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "induction"))
import bench


def source():
    code = [(HERE / "workloads.cairo").read_text()]
    for n in (0, 8, 32, 96):
        data = [(i * 37 + 13) % 409 for i in range(n)]
        raw = [x for i, amount in enumerate(data) for x in (i, amount, i%2)]
        text = "".join(chr(65 + i%26) for i in range(n))
        signed = [v-192 for v in data]
        packed = [(v * 16909061) % 2**32 for v in data]
        counts = Counter(v % 7 for v in data)
        poly = 0
        for v in data:
            poly = (poly * 17 + v) % (2**251 + 17 * 2**192 + 1)

        def check(name, inputs, expected):
            code.append(f"#[test]\nfn {name}_{n}() {{ assert!({name}({inputs}) == {expected}); }}")

        values = f"array!{data}.span()"
        for name in ("indexed", "iterated", "streaming"):
            check(name, values, sum(data))
        check("checksum", f'@"{text}"', sum(text.encode()))
        check("histogram", values, sum(v*(v-1)//2 for v in counts.values()))
        check("records", f"array!{raw}.span()", sum(data[1::2]))
        check("invoice", values+", 1750", sum(v+(1750*v+9999)//10000 for v in data))
        check("batch_transfer", values+", 0x100000000000000000000000000000000",
              (2**128 - sum(data), sum(data)))
        check("filter", values+", 300", f"array!{[v for v in data if v<256]}")
        check("prefix", values, f"array!{list(accumulate(data))}")
        check("unpack", f"array!{packed}.span()",
              sum((v >> 16) + ((v >> 8) & 255) + (v & 255) for v in packed))
        check("polynomial", values+", 17", poly)
        check("signed_change", f"array!{signed}.span()", sum(signed))
        check("bin_search", f"array!{sorted(data)}.span(), 13",
              "None" if not n else f"Some({sorted(data).index(13)})")
    return "\n".join(code)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
