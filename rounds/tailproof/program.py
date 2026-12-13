"""Parse complete numeric Sierra programs and pair each row with its CASM interval."""
from dataclasses import dataclass
import re

ID = r"\[(\d+)\]"
ENTRY = re.compile(ID+r"@(F\d+)\((.*?)\) -> \((.*?)\);")
TARGET = r"F\d+(?:_B\d+)?"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def match(pattern, text):
    m = re.fullmatch(pattern,text)
    require(m,"unrecognized fragment "+text[:120])
    return m.groups()


def ids(text):
    if not text:
        return ()
    return tuple(int(match(ID,item)[0]) for item in text.split(", "))


@dataclass(frozen=True)
class Row:
    op: str
    args: tuple
    branches: tuple


@dataclass
class Function:
    signature: tuple
    start: int
    rows: list
    trace: list

    @property
    def params(self):
        return self.signature[1]

    @property
    def recurse(self):
        return "function_call<user@["+self.signature[0]+"]>"


def row(text,aliases,targets):
    if text.startswith("return("):
        return Row("return",ids(match(r"return\((.*?)\);",text)[0]),())
    key,args,tail = match(ID+r"\((.*?)\) (.*);",text)
    if tail.startswith("->"):
        branches = ((None,ids(match(r"-> \((.*?)\)",tail)[0])),)
    else:
        body, = match(r"\{ (.*) \}",tail)
        parts = re.findall(r"(fallthrough|"+TARGET+r")\((.*?)\)",body)
        require(parts and " ".join(f"{t}({vs})" for t,vs in parts) == body,"bad edge")
        branches = tuple((None if t=="fallthrough" else targets[t],ids(vs)) for t,vs in parts)
    return Row(aliases[key],ids(args),branches)


def parse(record):
    types,aliases,labels,statements,signatures = {},{},{},[],[]
    for line in record["sierra"].splitlines():
        if not line:
            continue
        if line.startswith("type "):
            key,body = match("type "+ID+r" = (.+);",line)
            require(int(key) not in types,"duplicate type")
            types[int(key)] = body
        elif line.startswith("libfunc "):
            key,op = match("libfunc "+ID+r" = (.+);",line)
            require(key not in aliases,"duplicate libfunc")
            aliases[key] = op
        elif line.endswith(":"):
            label = line[:-1]
            require(re.fullmatch(TARGET,label) and label not in labels,"bad label")
            labels[label] = len(statements)
        elif ENTRY.fullmatch(line):
            fid,label,params,returns = match(ENTRY,line)
            args = tuple(tuple(map(int,match(ID+": "+ID,slot))) for slot in params.split(", ") if slot)
            signatures.append((label,(fid,args,ids(returns))))
        else:
            statements.append(line)
    trace = record["trace"]
    require(len(statements)==len(trace),"debug length")
    end = 0
    for i,(idx,start,stop,_,_) in enumerate(trace):
        require(idx==i and start==end and stop>=start,"bad code interval")
        end = stop
    require(end==len(record["words"]),"unaccounted code words")
    require(len(signatures)>0 and labels[signatures[0][0]]==0,"entry")
    funcs = {}
    for j,(label,signature) in enumerate(signatures):
        begin = labels[label]
        limit = labels[signatures[j+1][0]] if j+1 < len(signatures) else len(statements)
        require(begin<limit and label not in funcs,"function boundary")
        targets = {k:v-begin for k,v in labels.items() if begin<=v<limit}
        rows = [row(s,aliases,targets) for s in statements[begin:limit]]
        debug = trace[begin:limit]
        for s,(_,_,_,args,results) in zip(rows,debug,strict=True):
            require(len(s.args)==len(args) and len(s.branches)==len(results),"debug arity")
            for (_,vs),out in zip(s.branches,results,strict=True):
                require(len(vs)==len(out),"output arity")
            for ty,cells in args + sum(results,[]):
                require(ty in types and record["sizes"][str(ty)]==len(cells),"wrong cell width")
        funcs[label] = Function(signature,begin,rows,debug)
    return types,funcs


def compare(a,b):
    types,left = parse(a)
    other,right = parse(b)
    require(types==other and a["sizes"]==b["sizes"],"type declarations changed")
    require(list(left)==list(right),"changed function order")
    changes = []
    for label,f in left.items():
        g = right[label]
        require(f.signature==g.signature,"ABI changed")
        if f.rows != g.rows:
            changes.append((f,g))
    return types,changes
