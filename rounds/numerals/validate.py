"""Read straight-line constant CASM and instantiate the typed projection result."""
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def decode(text):
    pc=0
    stack=[]
    lines=text.splitlines()
    for line in lines[:-1]:
        match = re.fullmatch(r"\[ap \+ 0\] = (?:(\d+)|\[ap \+ -(\d+)\]), ap\+\+; // (\d+)",line)
        if match is None or int(match[3]) != pc:
            raise ValueError("Unknown instruction or wrong offset")
        value,back,_=match.groups()
        if value is not None:
            n=int(value)
            if n>=2**128:
                raise ValueError("Not a limb")
            stack.append(n)
            pc+=2
        else:
            index=int(back)
            if not 1<=index<=len(stack):
                raise ValueError("Outside literal frame")
            stack.append(stack[-index])
            pc+=1
    if not lines or lines[-1]!=f"ret; // {pc}" or len(stack)<7:
        raise ValueError("Bad return")
    return stack[-7:]


def check(text):
    outputs=decode(text)
    actual=str(outputs)
    source = (HERE/"Project.lean").read_text()+f"""
namespace Numerals
theorem actual :
    words (B-1 : Int) ++ words (B+5 : Int) ++ words (-1) ++ [36] = {actual} := by
  decide +kernel
#print axioms actual
end Numerals
"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"Run.lean"
        path.write_text(source)
        report = subprocess.check_output(["lean","-M","710","-DwarningAsError=true",path],
                                         text=True, timeout=120)
    assert "sorryAx" not in report and "_native" not in report
    for label in ("canonical","reassemble","actual"):
        assert f"Numerals.{label}'" in report
    print(report)
    count=0
    for match in re.finditer(r"\d+|\bap\b|ret",text):
        token=match.group()
        changed=str(int(token)+1) if token.isdigit() else "fp"
        trial=text[:match.start()]+changed+text[match.end():]
        try:
            if decode(trial)==outputs:
                raise AssertionError("Unhandled mutation")
        except ValueError:
            pass
        count+=1
    print("Mutations rejected", count)

SHAPE = """%{ (memory[ap + 0], memory[ap + 1]) = divmod(memory[fp + -3], #) %}
[ap + 1] = [[fp + -4] + 0], ap++;
[ap + 1] = [ap + 0] + #, ap++;
[ap + 0] = [[fp + -4] + 1], ap++;
[ap + -3] = [[fp + -4] + 2], ap++;
[ap + -1] = [ap + -4] * #;
[fp + -3] = [ap + -1] + [ap + -3];
[ap + 0] = [fp + -4] + #, ap++;
[ap + 0] = #, ap++;
[ap + 0] = #, ap++;
[ap + 0] = [ap + -6] + #, ap++;
ret;
"""
PATTERN = re.compile(r"(0|[1-9][0-9]{0,76})".join(map(re.escape,SHAPE.split("#"))))


def recognize(text):
    m = PATTERN.fullmatch(text)
    if m is None:
        raise ValueError("Changed opcode or stack offsets")
    values = tuple(map(int,m.groups()))
    if values != (10,2**128-10,10,3,0,0,48):
        raise ValueError("Changed arithmetic or result")
    return values


def digit(text):
    d,bump,mul,rc,tag,pad,add=recognize(text)
    source=(HERE/"Project.lean").read_text()+f"""
namespace Numerals
theorem actualDigit (x q r : Nat) (hx : x < 2^32) :
    digits x q r {bump} {mul} ↔ q = x / {d} ∧ r = x % {d} ∧
    {rc} = 3 ∧ {tag} = 0 ∧ {pad} = 0 ∧
    (r+{add})%P = x%10 + 48 ∧ r+{add} < 256 := by
  rw [show ({bump} : Nat) = B-{d} by decide, fixedRadix x {d} q r (by unfold B; omega) (by decide) (by decide)]
  unfold P
  omega
#print axioms actualDigit
end Numerals
"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"Digit.lean"
        path.write_text(source)
        report = subprocess.check_output(["lean","-M","710","-DwarningAsError=true",path],
                                         text=True,timeout=120)
    assert "sorryAx" not in report and "_native" not in report
    for theorem in ("fixedRadix","actualDigit"):
        assert f"Numerals.{theorem}'" in report
    print(report)
    lines=text.splitlines(keepends=True)
    changes=set()
    for i in range(len(lines)):
        changes.add("".join(lines[:i]+lines[i+1:]))
        changes.add("".join(lines[:i+1]+lines[i:]))
        if i and lines[i]!=lines[i-1]:
            changes.add("".join(lines[:i-1]+[lines[i],lines[i-1]]+lines[i+1:]))
    for match in re.finditer(r"-?\d+|\bap\b|\bfp\b|\+|\*",text):
        token=match.group()
        replacement={"ap":"fp","fp":"ap","+":"*","*":"+"}.get(token)
        if replacement is None:
            replacement=str(int(token)+1)
        changes.add(text[:match.start()]+replacement+text[match.end():])
    for changed in changes:
        try:
            recognize(changed)
        except ValueError:
            continue
        raise AssertionError("Unhandled digit mutation")
    print("Rejected digit mutations",len(changes))
