"""Fresh correlated inputs for independent tests of the combined release."""
from random import Random

KINDS = ("weighted", "counter", "ordered", "fields", "product", "quote", "window", "packet")
R = 1 << 128


def case(i, rng):
    kind = KINDS[i % len(KINDS)]
    choose = rng.choice
    err = None
    if kind in ("counter", "ordered", "weighted"):
        n = choose((0, 1, 2, 7, 13, 16))
        k = choose((n, n+1, rng.randrange(n+1), n))
        rows = [(choose((-32768, 32767, rng.randrange(-300, 300))), rng.randrange(-32768, 32768))
                for _ in range(n)]
        params = "xs:Span<(i16,i16)>, n:u32"
        args = f"array!{rows}.span(),{k}"
        result = "i64"
        ops = [(choose((-1,1)), choose((0,1))) for _ in range(choose((1,2,3,4,8,15,16,17)))]
        # Use both fields at least once in the two-source cases.
        ops[0] = (ops[0][0],0)
        if len(ops)>1:
            ops[-1] = (ops[-1][0],1)
        edits = "".join("s"+("+" if sign==1 else "-")+"="+("a","b")[j]+".into();" for sign,j in ops)
        loop,end = ("let mut i=0;while i<n {","i+=1;}") if kind=="counter" else ("for i in 0..n {","}")
        read = "let (a,b)=*xs.at(i);"
        guard = "if b<0 {panic_with_felt252('withheld');}" if kind=="ordered" else "let _=b;"
        body = "let mut s=0_i64;"+loop+read+guard+edits+end+"s"
        value = 0
        for index in range(k):
            if index>=n:
                err = "Index out of bounds"
                break
            if kind=="ordered" and rows[index][1]<0:
                err = "withheld"
                break
            value += sum(sign*rows[index][j] for sign,j in ops)
    elif kind in ("fields","packet"):
        width = choose((3,4,6,7,8,9,12))
        take = list(range(width)) if kind=="packet" else rng.sample(range(width),rng.randrange(2,width+1))
        rng.shuffle(take)
        length = choose((width, width+1, width-1, rng.randrange(width), width))
        data = [rng.randrange(1<<64) for _ in range(length)]
        params, args = "xs:Span<felt252>",f"array!{data}.span()"
        result = "Option<felt252>"
        reads = [f"let a{j}=*xs.get({j})?.unbox();" for j in take]
        body = "".join(reads)+"Some("+"+".join(f"a{j}*{k+1}" for k,j in enumerate(take))+")"
        value = "None" if max(take)>=length else f"Some({sum((k+1)*data[j] for k,j in enumerate(take))})"
    elif kind=="window":
        cap = choose((1<<8,1<<16,1<<32,1<<64,1<<128))
        ty = "u"+str(cap.bit_length()-1)
        a,b,fee = [choose((0,cap-1,1,rng.randrange(cap))) for _ in range(3)]
        params,args = f"a:{ty},b:{ty},fee:{ty}",f"{a},{b},{fee}"
        result = ty
        body = "let x=a-fee; let y=b-fee; if x<y {x} else {y}"
        value = min(a,b)-fee
        if value<0:
            err = ty+"_sub Overflow"
    else:
        w = choose((8,16,32,64))
        b = choose((0,1,(1<<w)-1,rng.randrange(1<<w)))
        a = choose((R-1,1,0,(R-1)//max(b,1),rng.randrange(R)))
        params,args = f"a:u128,b:u{w}",f"{a},{b}"
        if kind=="product":
            result, body = "u128","a*b.into()"
            value = a*b
            if value>=R:
                err = "u128_mul Overflow"
        else:
            d = choose((0, 1, 2**64-1, 2**64, R-1, rng.randrange(R)))
            params += ",d:u128"
            args += f",{d}"
            body = "let x:u256=a.into();let y:u256=b.into();let z:u256=d.into();((x*y)/z).try_into()"
            result = "Option<u128>"
            if d==0:
                err = "Division by 0"
                value = None
            else:
                value = "None" if a*b//d>=R else f"Some({a*b//d})"
    marker=f"#[should_panic(expected: ('{err}',))]\n" if err else ""
    expr=f"check_{i}({args})"
    check=f"let _={expr};" if err else f"assert!({expr}=={value});"
    return f"#[inline(never)]\nfn check_{i}({params})->{result} {{{body}}}\n#[test]\n{marker}fn case_{i}() {{{check}}}"


def source(seed):
    rng = Random(seed)
    return "\n\n".join(case(i,rng) for i in range(64))+"\n"
