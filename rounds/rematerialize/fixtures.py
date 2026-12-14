"""Specialized search, gather and checked reads with host-computed outputs."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench

SIZES=(0,1,2,3,4,8,16,32,64,128,256,512)


def source():
    code=["""
fn reverse(table: Span<felt252>, mut n: u32) -> felt252 {
    let mut total = 0;
    while n != 0 {
        n -= 1;
        total += *table.at(n);
    }
    total
}

fn search(table: Span<felt252>, key: felt252, first: u32) -> Option<u32> {
    let mut i=first;
    while i < table.len() {
        if *table.at(i) == key { return Some(i); }
        i += 1;
    }
    None
}

fn held(table: Span<felt252>, n: u32) -> felt252 {
    let mut total=0;
    for _i in 0..n { total += *table.at(0); }
    total
}

fn pair(data: (felt252,Span<felt252>), mut i: u32, mut total: felt252) -> felt252 {
    let (step, table)=data;
    if i==0 { return total; }
    i -= 1;
    total += step + *table.at(i);
    pair(data,i,total)
}

fn lookup(ctx:Option<Span<felt252>>, i:u32, total:felt252) -> felt252 {
    if i == 0 { return total; }
    match ctx {
        Some(table) => lookup(ctx,i-1,total + *table.at(i-1)),
        None => total,
    }
}
"""]
    for n in SIZES:
        xs=[j*17+5 for j in range(n)]
        t=f"array!{xs}.span()"
        jobs=[
            ("reverse", f"reverse({t},{n})",sum(xs)),
            ("partial", f"reverse({t},{n//2})",sum(xs[:n//2])),
            ("outside", f"reverse({t},{n+1})",None),
            ("search", f"search({t},0,0)", "None"),
            ("present", f"search({t},{xs[-1] if xs else 5},1)", f"Some({n-1})" if n>1 else "None"),
            ("first", f"search({t},5,0)","Some(0)" if n else "None"),
            ("held", f"held({t},{n})",5*n),
            ("pair", f"pair((7,{t}),{n},11)",11+7*n+sum(xs)),
            ("enum", f"lookup(Some({t}),{n},11)",11+sum(xs)),
            ("empty", f"lookup(None,{n},11)",11),
        ]
        for name,call,want in jobs:
            marker="#[should_panic(expected: ('Index out of bounds',))]\n" if want is None else ""
            check=f"let _={call};" if want is None else f"assert!({call}=={want});"
            code.append(f"#[test]\n{marker}fn test_{name}_{n}(){{{check}}}")
    return "\n".join(code)+"\n"


bench.source=source
if __name__=="__main__":
    bench.main()
