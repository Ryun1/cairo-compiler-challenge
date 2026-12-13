"""Expose both the selected value and the computed product."""

PAIRS = ((8, 16), (8, 32), (16, 32), (16, 64), (32, 64), (32, 128), (64, 128))


def sources():
    result = {}
    for w, k in PAIRS:
        result[
            f"calc_{w}_{k}"
        ] = f"""pub fn weight(x:i{w},y:i{w},p:bool,q:bool)->(i{k},i{k},i{k}) {{
    let a=relay(x,p);
    let b=conditional(x,y,p,q);
    (a,b,a*b)
}}
#[inline(never)]
fn select(x:i{w},p:bool)->i{k} {{
    if p {{return x.into();}};
    -7
}}
#[inline(never)]
fn relay(x:i{w},p:bool)->i{k} {{select(x,p)}}
#[inline(never)]
fn conditional(x:i{w},y:i{w},p:bool,q:bool)->i{k} {{
    let a=if p {{x.into()}} else {{y.into()}};
    if q {{return a;}}
    12
}}
"""
        result[
            f"read_{w}_{k}"
        ] = f"""pub fn read(x:i{w},p:bool,y:i{w})->(i{k},i{k},i{w},u32) {{
    let mut log=array![];
    let a=observed(x,p,ref log);
    let b:i{k}=y.into();
    (a,a*b,*log.at(0),log.len())
}}
#[inline(never)]
fn observed(x:i{w},p:bool,ref log:Array<i{w}>)->i{k} {{
    log.append(x);
    if p {{return x.into();}};
    -10
}}
"""
        result[f"maybe_{w}_{k}"] = f"""pub fn maybe(x:i{w},y:i{k},p:bool)->i{k} {{
    let z=unrestricted(x,y,p);
    let a:i{k}=x.into();
    z+a
}}
#[inline(never)]
fn unrestricted(x:i{w},y:i{k},p:bool)->i{k} {{
    if p {{return x.into();}} y
}}
"""
    result[
        "quote_32_128"
    ] = """pub fn quote(a:i16,b:i32,band:u8,delta:i32)->(i128,i128) {
    let x=annual(a,b,band);
    let y:i128=delta.into();
    (x,x*y)
}
#[inline(never)]
fn annual(a:i16,b:i32,band:u8)->i128 {
    match band { 0=>a.into(), 1=>b.into(), 2=>-1000, _=>1000 }
}
"""
    return result
