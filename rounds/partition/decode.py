"""Fail-closed decoder for unary unsigned decision trees on a fixed Cairo frame."""
import re

R = 1 << 128
NUMBER = r"(0|[1-9][0-9]*)"
DEST = "[ap + 0]"
INC = ", ap++;"


def expect(actual, expected):
    if actual != expected:
        raise ValueError(f"expected {expected}, got {actual}")


def immediate(text, start, end):
    m = re.fullmatch(re.escape(start)+NUMBER+re.escape(end),text)
    if not m:
        raise ValueError(text)
    return int(m[1])


class Decoder:
    """Follow forward word offsets and account for every line exactly once."""

    def __init__(self,lines,merged):
        self.ops = {}
        self.merged = merged
        self.rc = "[fp + -5]" if merged else "[fp + -4]"
        pending = None
        next_pc = 0
        for line in lines:
            if line.startswith("%{"):
                expect(pending,None)
                pending = line
                continue
            op,label = line.split(" // ")
            pc = int(label)
            if pc in self.ops or str(pc)!=label or pc<0:
                raise ValueError(line)
            # Deduced widths on the accepted subset. All other accepted
            # opcodes carry an immediate. Actual operand checks follow below.
            expect(pc,next_pc)
            single = (op=="ret;" or op.startswith("[ap + -1] = [[fp + ") or
                      op=="[ap + 0] = [fp + -4], ap++;")
            next_pc += 1 if single else 2
            self.ops[pc] = (pending,op)
            pending = None
        expect(pending,None)
        if list(self.ops)!=sorted(self.ops):
            raise ValueError("out-of-order instructions")
        self.consumed = set()

    def read(self,pc,hint=None):
        if pc not in self.ops or pc in self.consumed:
            raise ValueError(f"bad target or shared instruction {pc}")
        self.consumed.add(pc)
        actual,op = self.ops[pc]
        expect(actual,hint)
        return op

    def x(self,ap):
        return f"[ap + -{1+ap}]" if self.merged else "[fp + -3]"

    def branch(self,pc,ap,rc):
        hint = self.ops[pc][0]
        expr = "memory"+self.x(ap)+" + -"
        prefix = "%{ memory[ap + 0] = "
        low_first = hint.startswith(prefix+str(R))
        if low_first:
            b = immediate(hint,prefix+str(R)+" <= ("+expr,") % PRIME %}")
        else:
            b = immediate(hint,prefix+"("+expr,") % PRIME < "+str(R)+" %}")
        if not 0 < b < R:
            raise ValueError("boundary outside the unsigned range")
        expect(self.read(pc,hint),"jmp rel 7 if [ap + 0] != 0, ap++;")
        value = self.x(ap+1)
        low = f"{DEST} = {value} + {R-b}{INC}"
        high = f"{value} = {DEST} + {b}{INC}"
        check = f"[ap + -1] = [{self.rc} + {rc}];"
        fallthrough = self.read(pc+2)
        expect(self.read(pc+4),check)
        jump = immediate(self.read(pc+5),"jmp rel ",";")
        taken = self.read(pc+7)
        expect(self.read(pc+9),check)
        yes,no = (taken,fallthrough) if low_first else (fallthrough,taken)
        expect(yes,low)
        two = no!=high
        if two:
            expect(no,f"{DEST} = {value} + -{b}{INC}")
        first = self.node(pc+10,ap+2,rc+1)
        second = self.node(pc+5+jump,ap+2,rc+1)
        left,right = (first,second) if low_first else (second,first)
        return f"(.branch {str(two).lower()} {b} {left} {right})"

    def node(self,pc,ap,rc):
        if pc not in self.ops:
            raise ValueError(f"unresolved branch destination {pc}")
        if self.ops[pc][0]:
            return self.branch(pc,ap,rc)
        op = self.ops[pc][1]
        if op.startswith("ap += "):
            ap += immediate(self.read(pc),"ap += ",";")
            pc += 2
        # A temporary subtraction may be emitted before the four return cells.
        sub = None
        if pc in self.ops and self.ops[pc][1].startswith(self.x(ap)+" = "):
            sub = immediate(self.read(pc),self.x(ap)+" = "+DEST+" + ",INC)
            ap += 1
            pc += 2
        expect(self.read(pc),f"{DEST} = {self.rc} + {rc}{INC}")
        for off in (2,4):
            expect(self.read(pc+off),f"{DEST} = 0{INC}")
        out = self.read(pc+6)
        expect(self.read(pc+8),"ret;")
        if sub is not None:
            add = immediate(out,DEST+" = [ap + -4] + ",INC)
            return f"(.affine {sub} {add})"
        x = self.x(ap+3)
        if out.startswith(x+" = "):
            sub = immediate(out,x+" = "+DEST+" + ",INC)
            return f"(.affine {sub} 0)"
        if out.startswith(DEST+" = "+x+" + "):
            add = immediate(out,DEST+" = "+x+" + ",INC)
            return f"(.affine 0 {add})"
        return f"(.literal {immediate(out,DEST+' = ',INC)})"

    def decode(self):
        start = 0
        if self.merged:
            # The Cairo bool is at fp-3, with the unsigned argument at fp-4.
            expect(self.read(0),"jmp rel 5 if [fp + -3] != 0;")
            expect(self.read(2),"[ap + 0] = [fp + -4], ap++;")
            expect(self.read(3),"jmp rel 4;")
            expect(self.read(5),"[ap + 0] = 999, ap++;")
            start = 7
        tree = self.node(start,0,0)
        expect(self.consumed,set(self.ops))
        return tree
