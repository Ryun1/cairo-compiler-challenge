"""One admitted iteration of the generated two-source queue reducer."""
from dataclasses import dataclass,field
from itertools import product
from pathlib import Path
import re
import sys

HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME.parent/"serde"))
from replay import Path as State,CELL,require,var,const,plus,offset

ENTRY=71
PANIC=int.from_bytes(b"u64_add Overflow","big")


@dataclass
class Queue(State):
    pc:int=ENTRY
    memory:dict=field(default_factory=lambda:dict(zip(range(-9,0),map(var,(
        "rc","gas","a","b","c","d","sum","fp","pc")))))

    def eq(self,op):
        m=re.fullmatch(rf'({CELL}) = \[({CELL}) \+ (\d+)\]',op)
        if not m:
            require(self.equation(op))
            return
        lhs,p,shift=m.groups()
        ptr=plus(self.load(p),const(shift))
        if ptr in (var("a"),var("c")):
            name="first" if ptr==var("a") else "second"
            self.put(lhs,var(name))
            self.reads.append(name)
        elif ptr==var("error"):
            self.writes.append(self.load(lhs))
        else:
            require(offset(ptr,"rc")==len(self.check))
            self.check.append(self.load(lhs))

    def step(self,code,nxt,left,right,success,alias=None):
        while True:
            pc=self.pc
            require(pc not in self.seen)
            self.seen.add(pc)
            if alias and pc==alias[0]:
                require(self.load(alias[1])==self.load(alias[2]),"non-alias",alias)
            op=code[pc]
            inc=int(op.endswith(", ap++"))
            op=op.removesuffix(", ap++")
            self.pc=nxt.get(pc)
            if op=="ret":
                require(inc==0)
                if not self.calls:
                    return self.validate(False,left,right,success)
                self.fp,self.pc=self.calls.pop()
                continue
            m=re.fullmatch(r'ap \+= (\d+)',op)
            if m:
                require(not inc)
                if m[1]=="1":
                    require(pc==max(code)-6 and len(self.calls)==2)
                    self.put("[ap + 0]",var("error"))
                self.ap+=int(m[1])
                continue
            m=re.fullmatch(r'call rel (-?\d+)',op)
            if m:
                target=pc+int(m[1])
                require(not inc and len(self.calls)<2)
                if target==ENTRY:
                    require(not self.calls and code[self.pc]=="ret")
                    return self.validate(True,left,right,success)
                self.calls.append((self.fp,self.pc))
                self.put("[ap + 0]",var("saved_fp"))
                self.put("[ap + 1]",var("saved_pc"))
                self.ap+=2
                self.fp=self.ap
                self.pc=target
                # The read helper can run twice with different arguments.
                if target==0:
                    require(len(self.condition)<2)
                    self.seen.difference_update(range(19))
                continue
            m=re.fullmatch(rf'jmp rel (-?\d+)(?: if ({CELL}) != 0)?',op)
            if m:
                taken=True
                if m[2]:
                    ref=m[2]
                    if self.address(ref) not in self.memory:
                        require(ref=="[ap + 0]" and inc)
                        if pc==ENTRY:
                            require(pc+int(m[1])==78)
                        else:
                            self.witnesses+=1
                            taken=success
                        self.put(ref,var(f"w{self.witnesses}"))
                    else:
                        value=self.load(ref)
                        if value in (const(0),const(1)):
                            taken=bool(value)
                        elif value==plus(var("b"),var("a"),-1):
                            self.condition.append("left")
                            taken=left
                        elif value==plus(var("d"),var("c"),-1):
                            self.condition.append("right")
                            taken=right
                        else:
                            raise ValueError(value)
                if taken:
                    self.pc=pc+int(m[1])
            else:
                self.eq(op)
            self.ap+=inc

    def validate(self,tail,left,right,success):
        size=7 if tail else 8
        args=[self.memory[i] for i in range(self.ap-size,self.ap)]
        offset(args.pop(1),"gas")
        offset(self.check[0],"gas")
        require(self.condition==(["left"] if left else ["left","right"]))
        require(offset(args[0],"rc")==len(self.check))
        require(self.witnesses==int(left or right))
        a,b,c,d,s=map(var,("a","b","c","d","sum"))
        if not left and not right:
            require(not tail and len(self.check)==1 and not self.reads and not self.writes)
            require(args[1:]==[const(0),a,b,c,d,s])
            return "done"
        src="first" if left else "second"
        total=plus(s,var(src))
        require(self.reads==[src] and len(self.check)==2)
        require(self.check[1]==plus(total,const((2**128 if success else 0)-2**64)))
        require(tail==success)
        if success:
            require(not self.writes and args[1:]==[
                plus(a,const(int(left))),b,plus(c,const(int(not left))),d,total])
            return src
        require(self.writes==[const(PANIC)])
        require(args[1:]==[const(1),const(0),const(0),const(0),
                            var("error"),plus(var("error"),const(1))])
        return src+" overflow"


def parse(text):
    code={}
    for line in re.sub(r"%\{.*?%\}\n","",text,flags=re.S).splitlines():
        op,pos=line.rsplit("; // ",1)
        pos=int(pos)
        require(not code or pos>next(reversed(code)))
        code[pos]=op
    return code


def paths(code,alias=None):
    require(code[52]=="call rel 19")
    visits=set()
    nxt=dict(zip(code,list(code)[1:]))
    results=[]
    for args in product((False,True),repeat=3):
        q=Queue()
        results.append(q.step(code,nxt,*args,alias=alias))
        visits.update(q.seen)
    return results,visits


def check():
    for label in ("before","after"):
        code=parse((HOME/f"queued_{label}.casm").read_text())
        results,visits=paths(code)
        print(label,results,len(visits))
        require(len(set(results))==5)
        if label=="before":
            old=results
        else:
            require(results==old)
    tried=0
    aliases=[]
    sites=set()
    for pc in sorted(visits):
        s=code[pc]
        for m in re.finditer(r"\[(?:ap|fp) \+ (-?\d+)\]",s):
            for delta in (-1,1):
                edit=s[:m.start(1)]+str(int(m[1])+delta)+s[m.end(1):]
                sites.add(pc)
                tried+=1
                try:
                    paths({**code,pc:edit})
                    new=m[0].replace(m[1],str(int(m[1])+delta))
                    aliases.append((pc,m[0],new))
                except (KeyError,ValueError,IndexError):
                    pass
    for alias in aliases:
        paths(code,alias=alias)
    require((tried,len(sites),len(aliases))==(284,78,3))
    print("stack mutations",tried,"sites",len(sites),"unchanged aliases",aliases)


if __name__=="__main__":
    check()
