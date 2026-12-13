"""Verify the transformed loop, every surrounding word, relative jumps and all hints."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from images import HERE, OUT, digest, sources

W=2**128
SCALAR=HERE.parent/"sumproof"


def hints(text):
    result={}
    for row in re.split(r"(?<=\)), (?=\(\d+, )",text[1:-1]):
        m=re.fullmatch(r"\((\d+), (.+)\)",row)
        pc=int(m[1])
        assert pc not in result
        result[pc]=m[2]
    return result


def relocate(scalar,pc,k):
    delta=49+2*k
    old=scalar["words"]
    first=len(old)-17
    # The extra out-of-gas site calls the existing helper first. The two
    # five-word literal wrappers therefore change order. Validate both
    # layouts before translating every call to the same logical target.
    assert old[first+6]==int.from_bytes(b"Out of gas","big")
    assert old[first+1]!=old[first+6]
    assert old[first]==old[first+5] and old[first+2]==old[first+7]
    assert old[first+3]==8 and old[first+8]==3
    assert old[first+4]==old[first+9]
    def shift(addr):
        if first<=addr<first+5:
            return addr+delta+5
        if first+5<=addr<first+10:
            return addr+delta-5
        return addr+delta if addr>=pc else addr
    expect=[None]*(len(old)+delta)
    i=0
    while i<len(old):
        flags=old[i]>>48
        expect[shift(i)]=old[i]
        if flags&4:
            immediate=old[i+1]
            if flags&(256|512|4096):
                target=i+immediate
                assert 0<=target<len(old)
                immediate=shift(target)-shift(i)
            expect[shift(i+1)]=immediate
            i+=1
        i+=1
    fix={shift(i):v for i,v in hints(scalar["hints"]).items()}
    debit=1440+200*k
    fix[pc]=('[Core(Core(TestLessThanOrEqual { lhs: Immediate(BigIntAsHex { value: '
             +str(debit)+' }), rhs: Deref(CellRef { register: AP, offset: -4 }), '
             'dst: CellRef { register: AP, offset: 0 } }))]')
    fix[pc+10]=('[Core(Core(TestLessThanOrEqualAddress { lhs: BinOp(BinOpOperand { op: Add, '
                'a: CellRef { register: AP, offset: -5 }, b: Immediate(BigIntAsHex { value: '
                +str(k)+' }) }), rhs: Deref(CellRef { register: AP, offset: -4 }), '
                'dst: CellRef { register: AP, offset: 0 } }))]')
    return expect,fix,shift(first+5)-(pc+30+2*k)


def main():
    if not __debug__:
        raise ValueError("Enable assertions")
    data=json.loads((HERE/"images.json").read_text())
    prior=json.loads((SCALAR/"receipt.json").read_text())["programs"]["B"]
    assert data["sources"]==sources()
    assert data["pins"]["commit"]=="9811ed653fac3a98ef816c6b08707f728ed977ab"
    for f,h in data["pins"]["inputs"].items():
        assert digest(HERE/f)==h
    assert data["order"]==[1,8,16,16,8,1]
    assert data["digests"]==[hashlib.sha256(json.dumps(data["cases"][str(w)],
                                      sort_keys=True).encode()).hexdigest() for w in data["order"]]
    defs=[SCALAR/(n+".lean") for n in ("Casts","Sum","Headroom","Bridge")]
    code=[p.read_text() for p in [*defs,HERE/"Chunks.lean",HERE/"Layout.lean"]]
    code.append("open Checked.Reduction")
    count=0
    for name in sources():
        base=data["cases"]["1"][name]
        assert base=={key:prior[name][key] for key in ("words","hints")}
        pc=prior[name]["trace"][67][1]
        for k in (8,16):
            actual=data["cases"][str(k)][name]
            exp,fix,delta=relocate(base,pc,k)
            assert hints(actual["hints"])==fix
            end=pc+49+2*k
            segment=actual["words"][pc:end]
            exp[pc:end]=segment
            assert actual["words"]==exp
            code.append(f"example : chunkWords {k} {delta} = {segment} := by decide")
            count+=len(segment)
    with tempfile.TemporaryDirectory(dir=HERE.parents[1]/"workspace") as tmp:
        test=Path(tmp)/"Images.lean"
        test.write_text("\n".join(code))
        output=subprocess.check_output(["lean","-DwarningAsError=true",test],text=True,
                                       stderr=subprocess.STDOUT)
        assert "sorryAx" not in output
    print("matched",count,"chunk words and every relocated instruction and hint")


if __name__=="__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print(exc.output[-1300:])
        raise
