"""Independent parser checks including partial cursor and invalid report inputs."""
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    parts=[(HERE/n).read_text() for n in ("payments.cairo","cursor.cairo")]
    def test(name,expr,panic=None):
        annotation=f"#[should_panic(expected: ('{panic}',))]\n" if panic else ""
        parts.append(f"#[test]\n{annotation}fn {name}() {{ {expr}; }}\n")
    def span(values):
        return "array!"+str(values)+".span()"
    rng=random.Random(0x175AC)
    for n in (0,1,3,16,96):
        for mode in ("all","mixed","none"):
            raw=[]
            received=fees=0
            for i in range(n):
                flag={"all":1,"mixed":rng.choice([0,0,1,2]),"none":0}[mode]
                identifier=rng.randrange(2**32)
                amount=rng.randrange(2**64)
                fee=rng.randrange(2**16)
                raw.extend([identifier,amount,fee,flag])
                if flag:
                    received+=amount
                    fees+=fee
            test(f"{mode}_{n}",f"assert!(report({span(raw)})==({received},{fees}))")
    for i,tail in enumerate([[5],[5,2],[5,2,0],[2**32,1,2,1],[0,2**64,1,2],
                             [1,0,2**16,0]]):
        for j,prefix in enumerate([[],[5,6,7,1]*5]):
            test(f"bad_report_{i}_{j}",f"report({span(prefix+tail)})","invalid payment")
    for i,(raw,amount,consumption) in enumerate([
        ([],0,0),([1],None,1),([1,2],None,2),([2**16,5,1],None,1),
        ([2,2**64,1,2],None,2),([1,2,3],2,3),([65535,2**64-1,1,2],2**64-1,3),
        ([123,999,0],0,3),([2**250,5],None,1),([1,2**250,1],None,2)]):
        arg=span(raw)
        ok="true" if raw and amount is not None else "false"
        test(f"cursor_{i}",f"assert!(consumed({arg})==({ok},{len(raw)-consumption}))")
        if amount is None:
            test(f"reject_{i}",f"decode({arg})","invalid quote")
        else:
            test(f"decode_{i}",f"assert!(decode({arg})=={amount})")
    test("unequal","assert!(separate(array![1].span(),array![8,900,1].span())==900)")
    test("empty_guard","assert!(separate(array![].span(),array![8,900,1].span())==777)")
    test("empty_data","separate(array![1].span(),array![].span())","wrong input")
    test("not_inlined","assert!(pinned(array![1,500,1].span())==500)")
    test("advanced","assert!(after_move(array![8,7,42,0].span())==42)")
    test("advanced_short","after_move(array![1,2,3].span())","missing quote")
    return "\n".join(parts)


if __name__=="__main__":
    bench.source=source
    bench.main()
