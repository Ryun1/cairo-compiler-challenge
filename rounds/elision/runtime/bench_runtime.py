"""Interleaved release counters, retaining the complete static-divisor suite."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import examples

WORD = examples.WORD


def source():
    rng = random.Random(0x515E)
    code = [examples.source(), (HERE / "runtime.cairo").read_text()]
    for n in (0, 1, 16, 96):
        entries = [(rng.randrange(WORD), rng.randrange(1, 10**8)) for _ in range(n)]
        expected = sum(x // y for x, y in entries)
        code.append(f"""#[test]
fn distribute_{n}() {{
    assert!(distribute(array!{entries}.span()) == {expected});
}}""")
    code.append("#[test]\nfn chains() {")
    for x in (0, 1, WORD//2-1, WORD//2, WORD-1):
        for y, z in ((1, 1), (1, WORD-1), (2, 7), (WORD-1, 2), (3, 10**18),
                     (WORD//2, WORD//2-1), (WORD//2+1, 2), (rng.randrange(1, WORD), 9)):
            code.append(f"    assert!(runtime_chain({x},{y},{z}) == {x//y%z});")
    code.append("}")
    code.append("#[test]\nfn wide_numerators() {")
    for y in (1, 3, WORD//2, WORD-1):
        x = rng.randrange(WORD)
        code.append(f"    assert!(high_input({x},{y}) == {divmod(x+WORD,y)});")
    code.append("}")
    return "\n".join(code)+"\n"


examples.bench.source = source
if __name__ == "__main__":
    examples.bench.main()
