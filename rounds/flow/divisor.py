"""Direct oracle for division, narrowing, exact boundary and fallback cases."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import tempfile

from measure import ENV, HERE, WORK, digest, host, parse, revision, verify


def generate():
    rng = random.Random(187)
    code = ["use core::num::traits::DivRem;"]
    count = 0
    for n in (8,16,32,64,128):
        cap = 2**n-1
        k = max(n//2,8)
        divisors = [1,2,3,135,143,2**(n//2),2**(n//2)+1,cap]
        if n==128:
            divisors.extend([2**122-1,2**122])
        for j,d in enumerate(divisors+[None]):
            fn = f"case_{n}_{j}"
            dynamic = d is None
            rhs = "d" if dynamic else str(d)
            params = f", d: NonZero<u{n}>" if dynamic else ""
            code.append(f"""
#[inline(never)]
fn {fn}(x: u{n}{params}) -> (u{n}, u{n}, Option<u{k}>, Option<u{k}>) {{
    let (q,r) = DivRem::div_rem(x,{rhs});
    (q,r,q.try_into(),r.try_into())
}}
#[test]
fn test_{fn}() {{""")
            count += 1
            def narrow(x):
                return f"Some({x})" if x < 2**k else "None"
            for divisor in ([2,3,cap] if dynamic else [d]):
                args = f",{divisor}" if dynamic else ""
                for x in sorted({0,1,divisor-1,divisor,min(divisor+1,cap),cap-1,cap,
                                 min(2**k*divisor,cap),min(2**k*divisor-1,cap),
                                 *(rng.randint(0,cap) for _ in range(6))}):
                    q,r = divmod(x,divisor)
                    code.append(f"    assert!({fn}({x}{args})==({q},{r},{narrow(q)},{narrow(r)}));")
            code.append("}")
    return "\n".join(code)+"\n",count


def chains():
    rng = random.Random(479)
    code = ["use core::num::traits::DivRem;"]
    pairs = [(2**64,2**32),(2**32,2**16),(135,128),(143,128),(65537,256),(2**120,128)]
    for i,(a,b) in enumerate(pairs):
        code.append(f"""
#[inline(never)]
fn split_{i}(x: u128) -> (u128, u128, Option<u32>, Option<u32>, Option<u8>, Option<u8>) {{
    let (q,r) = DivRem::div_rem(x,{a});
    let (qh,ql) = DivRem::div_rem(q,{b});
    let (rh,rl) = DivRem::div_rem(r,{b});
    (q,r,qh.try_into(),ql.try_into(),rh.try_into(),rl.try_into())
}}
#[test]
fn test_split_{i}() {{""")
        def option(n,width):
            return f"Some({n})" if n < 2**width else "None"
        for x in sorted({0,1,a-1,a,a+1,b-1,b,b+1,a*b-1,a*b,2**128-1,
                         *(rng.randrange(2**128) for _ in range(20))}):
            q,r = divmod(x,a)
            qh,ql = divmod(q,b)
            rh,rl = divmod(r,b)
            result = f"({q},{r},{option(qh,32)},{option(ql,32)},{option(rh,8)},{option(rl,8)})"
            code.append(f"    assert!(split_{i}({x})=={result});")
        code.append("}")
    return "\n".join(code)+"\n",len(pairs)


def proof(chain=False):
    out = subprocess.check_output(["lean","-DwarningAsError=true",HERE/("Limbs.lean" if chain else "Divisor.lean")],text=True)
    if "sorryAx" in out:
        raise ValueError("Unproved rule")
    return out


def review(data, chain=False):
    src,count = chains() if chain else generate()
    if data["source"]!=hashlib.sha256(src.encode()).hexdigest() or data["proof"]!=proof(chain):
        raise ValueError("Changed generator or theorem")
    changes = verify(data)
    if len(data["samples"][0]["vm"])!=count:
        raise ValueError("Missing tests")
    print(count, "functions",src.count("assert!("),"assertions")
    for change in changes:
        print(*change)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",default="static")
    p.add_argument("--candidate",default="unroll")
    p.add_argument("--chain",action="store_true")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use new path")
    trees = {"A":WORK/args.baseline,"B":WORK/args.candidate}
    tools = {a:t/"target/release/cairo-test" for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),binary=digest(tools[a])) for a,t in trees.items()}
    data = dict(machine=host(),revisions=pins(),proof=proof(args.chain),samples=[])
    src,count = chains() if args.chain else generate()
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        f = Path(tmp)/"split.cairo"
        f.write_text(src)
        data["source"] = digest(f)
        for arm in "ABBA":
            out = subprocess.check_output([tools[arm],"--print-resource-usage","-s",f],
                                          cwd=trees[arm],env=ENV,text=True,timeout=300)
            data["samples"].append(dict(arm=arm,vm=parse(out,count)))
            print(arm,flush=True)
    if pins()!=data["revisions"]:
        raise ValueError("Compiler changed")
    review(data,args.chain)
    with args.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
