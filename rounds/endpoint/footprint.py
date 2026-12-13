"""Record original and optimized class size, selector and ABI evidence."""
from pathlib import Path
import json
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"linearmul"))
import deployed

PINS={"linearmul":deployed.PINS["linearmul"],"endpoint":"44d78803adb3e088af3e6d811e6ba883bb6bc9ab"}


def sources():
    programs={}
    for k in (16,32,64,128):
        t=f"i{k}"
        s=f"i{k//2}"
        for name,expr in [("inc","a.overflowing_add(1)"),("dec","a.overflowing_add(-1)"),
                          ("upper","a.overflowing_sub(-1)"),("outside","a.overflowing_add(-2)"),
                          ("dot","(x*y).overflowing_add(u*v)")]:
            args=f"a:{t}"
            if name=="dot":
                args=f"a:{s},b:{s},c:{s},d:{s}"
                expr=f"let x:{t}=a.into();let y:{t}=b.into();let u:{t}=c.into();let v:{t}=d.into(); {expr}"
            programs[f"{name}_{k}"]=f"""#[starknet::contract]
mod Limits {{
    use core::num::traits::{"OverflowingSub" if name=="upper" else "OverflowingAdd"};
    #[storage]
    struct Storage {{}}
    #[external(v0)]
    fn adjust(self:@ContractState,{args})->({t},bool) {{ {expr} }}
}}
"""
    return programs


def review(data):
    deployed.check(data,PINS,sources(),__file__)
    assert data["linker"]==deployed.digest(Path(deployed.__file__))
    a,b=data["samples"][:2]
    for name in sources():
        if name.startswith(("inc_","outside_")):
            assert a[name]==b[name]


if __name__=="__main__":
    data=deployed.build(PINS,sources(),__file__)
    with Path(sys.argv[1]).open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")
    review(data)
