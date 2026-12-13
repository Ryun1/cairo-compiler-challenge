"""All residues, all widths, first and later failure, and false-negative admission."""
from pathlib import Path
from itertools import combinations
import random

PAIRS=tuple(combinations([8,16,32,64,128],2))


def source(i):
    small,wide=PAIRS[i]
    rng=random.Random(837117+i)
    top=(1<<small)-1
    bound=(1<<wide)-1
    lines=[f"""#[inline(never)]
fn sum(input: Span<u{small}>, mut acc:u{wide}) -> u{wide} {{
    for x in input {{ acc += (*x).into(); }};
    acc
}}
#[inline(never)]
fn take(mut input: Span<u{small}>, mut acc:u{wide}) -> u{wide} {{
    while let Some(x) = input.pop_front() {{ acc += (*x).into(); }};
    acc
}}"""]
    def case(label,inputs,seed):
        result=seed+sum(inputs)
        assert all(0<=n<=top for n in inputs) and 0<=seed<=bound
        for mode in ("sum","take"):
            call=f"{mode}(array!{inputs}.span(),{seed})"
            lines.append("#[test]")
            if result>bound:
                lines.append(f"#[should_panic(expected: ('u{wide}_add Overflow',))]")
                stmt=f"{call};"
            else:
                stmt=f"assert!({call} == {result});"
            lines.append(f"fn {mode}_{label}() {{ {stmt} }}")
    for n in (*range(50),63,64,65,96,97,128,129,255,256,257):
        case(f"walk_{n}",[rng.randrange(top+1) for _ in range(n)],0)
    for n in [1,7,8,9,15,16,17,31,32,33]:
        case(f"exact_{n}",[top]*n,bound-n*top)
        case(f"late_{n}",[top]*n,bound-n*top+1)
        case(f"early_{n}",[1]*n,bound)
        case(f"cold_{n}",[0]*n,bound)
    return "\n".join(lines)+"\n"
