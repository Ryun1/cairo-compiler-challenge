"""Source plus a separate host interpreter for ordinary accounting operations."""
from random import Random

SIZES=(1,2,3,4,8,15,16,17)


def source(kind):
    loops=[]
    def loop(name,out,parameters,init,body,ret):
        start,finish=("let mut i=0; while i<rows.len() {","i += 1; }") if kind=="counter" else ("for i in 0..rows.len() {","}")
        loops.append(f"""pub fn {name}(rows:Span<(i16,i16,u16)>{parameters})->{out}{{
    {init}
    {start}
        let (a,b,c)=*rows.at(i);
        {body}
    {finish}
    {ret}
}}
""")
    for size in SIZES:
        steps=("s+=a.into();","s-=b.into();","s+=a.into();","s+=b.into();")
        updates=" ".join(steps[j%4] for j in range(size))
        loop("net"+str(size),"i64","","let mut s=0_i64;","let _=(b,c);"+updates,"s")
    loop("totals","(i64,u64)","","let mut s=0_i64; let mut n=0_u64;",
         "s+=a.into(); n+=c.into(); s-=b.into(); n+=c.into();","(s,n)")
    loop("record","(i64,Array<i16>)","","let mut s=0_i64; let mut log=array![];",
         "let _=c; s+=a.into(); log.append(b); s-=b.into();","(s,log)")
    loop("prefixes","(i64,Array<i64>)","","let mut s=0_i64; let mut log=array![];",
         "let _=c; s+=a.into(); log.append(s); s-=b.into();","(s,log)")
    loop("credit","i64",",mut s:i64","",
         "s+=a.into(); if c==0 {panic_with_felt252('limit');} s-=b.into();","s")
    loop("checked","i64","","let mut s=0_i64;",
         "s+=a.into(); if c==0 {panic_with_felt252('limit');} s-=b.into();","s")
    return {"batches":"\n".join(loops)}


def examples():
    rng=Random(7328)
    for size in (0,1,2,3,7,31,128,256,1024,4096):
        yield [[j%65536-32768,32767-j%65536,65535] for j in range(size)]
    for _ in range(240):
        def signed():
            return rng.choice((-32768,32767,0,-1,1,rng.randrange(-32768,32768)))
        yield [[signed(),signed(),rng.choice((0,1,65535,rng.randrange(65536)))]
               for i in range(rng.randrange(16))]


def jobs():
    for case,xs in enumerate(examples()):
        def entry(method,expected,*args,label=""):
            if isinstance(expected,str):
                outcome={"panic":[int.from_bytes(expected.encode(),"big")]}
            else:
                outcome={"ok":expected}
            return dict(module="batches",method=method,args=[xs,*args],expect=outcome,
                        id=f"{case}.{method}{label}")
        a_total=sum(x[0] for x in xs)
        b_total=sum(x[1] for x in xs)
        for size in SIZES:
            whole,left=divmod(size,4)
            tail=[0,a_total,a_total-b_total,2*a_total-b_total][left]
            yield entry("net"+str(size),2*whole*a_total+tail)
        yield entry("totals",[a_total-b_total,2*sum(x[2] for x in xs)])
        yield entry("record",[a_total-b_total,[x[1] for x in xs]])
        prefixes=[]
        balance=0
        for a,b,c in xs:
            prefixes.append(balance+a)
            balance+=a-b
        yield entry("prefixes",[balance,prefixes])
        def update(value):
            for a,b,c in xs:
                value+=a
                if not -(1<<63)<=value<(1<<63):
                    return "i64_add "+("Underflow" if value<0 else "Overflow")
                if c==0:
                    return "limit"
                value-=b
                if not -(1<<63)<=value<(1<<63):
                    return "i64_sub "+("Underflow" if value<0 else "Overflow")
            return value
        yield entry("checked",update(0))
        for i,start in enumerate((0,-(1<<63),(1<<63)-1)):
            yield entry("credit",update(start),start,label="."+str(i))
