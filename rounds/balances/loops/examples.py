"""Two balances updated with checked narrow amounts and wider negative controls."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"induction"))
import bench


def source():
    code = []
    word = 2**128
    top = word**2-1
    for width in (32,64,128,256):
        name = f"transfer_{width}"
        code.append(f"""
#[inline(never)]
fn {name}(items: Span<u{width}>, initial: u256, prior: u256) -> (u256,u256) {{
    let mut balance = initial;
    let mut spent = prior;
    for item in items {{
        let amount: u256 = {"*item" if width == 256 else "(*item).into()"};
        balance -= amount;
        spent += amount;
    }};
    (balance, spent)
}}
""")
        rng = random.Random(2087+width)
        # Simultaneous borrow/carry, zeros, final exact zero, full-range
        # credit and narrow debits, and independent random limb sequences.
        maximum = 2**width-1
        vectors = [([],top,0),([1],word,word-1),([0,1],1,top-1),
                   ([1,0,2],word+1,word-3),([maximum],maximum,0)]
        for n in (8,32,96):
            values = [rng.randrange(2**min(width,245)) for _ in range(n)]
            vectors.append((values,top-sum(values),word-1))
        for i,(values,start,prior) in enumerate(vectors):
            x = start - sum(values)
            y = prior + sum(values)
            assert 0 <= x <= top and 0 <= y <= top
            a = ",".join(map(str,values))
            code.append(f"""#[test]
fn {name}_success_{i}() {{
    assert!({name}(array![{a}].span(),{start},{prior}) == ({x},{y}));
}}""")
        for case,init,prior,tag in (("debit",3,0,"sub"),("credit",4,top-3,"add"),
                                    ("priority",3,top-3,"sub")):
            code.append(f"""#[test]
#[should_panic(expected: ('u256_{tag} Overflow',))]
fn {name}_{case}() {{
    {name}(array![1,2,1].span(),{init},{prior});
}}""")
    return "\n".join(code)+"\n"


if __name__ == "__main__":
    bench.source = source
    bench.main()
