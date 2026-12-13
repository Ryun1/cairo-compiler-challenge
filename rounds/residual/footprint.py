"""Record original and optimized class size, selector and ABI evidence."""
from pathlib import Path
import json
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"linearmul"))
import deployed

PINS={"endpoint":"44d78803adb3e088af3e6d811e6ba883bb6bc9ab","residual":"7972960fe563455c13681eb5507aff851079180f"}


def sources():
    programs={}
    for k in (32,64,128):
        t=f"i{k}"
        s=f"i{k//2}"
        for name,expr in [("spread","b+y"),("sum","b-y"),("different","d+y"),
                          ("join","if p {b+y} else {y}"),("prices","b+y*w")]:
            args=f"b:{t},a:{s},c:{s}"
            left="b+x"
            casts=f"let x:{t}=a.into();let y:{t}=c.into();"
            if name=="prices":
                args+=f",d:{s},e:{s}"
                casts+=f"let z:{t}=d.into();let w:{t}=e.into();"
                left="b+x*z"
            elif name=="join":
                args+=",p:bool"
            elif name=="different":
                args+=f",d:{t}"
            programs[f"{name}_{k}"]=f"""#[starknet::contract]
mod Book {{
    #[storage]
    struct Storage {{}}
    #[external(v0)]
    fn snapshots(self:@ContractState,{args})->({t},{t},{t}) {{
        {casts}
        let u={left};
        let v={expr};
        (u,v,u-v)
    }}
}}
"""
    return programs


def review(data):
    deployed.check(data,PINS,sources(),__file__)
    assert data["linker"]==deployed.digest(Path(deployed.__file__))
    a,b=data["samples"][:2]
    for name in sources():
        if name.startswith(("different_","join_")):
            assert a[name]==b[name]


if __name__=="__main__":
    data=deployed.build(PINS,sources(),__file__)
    with Path(sys.argv[1]).open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")
    review(data)
