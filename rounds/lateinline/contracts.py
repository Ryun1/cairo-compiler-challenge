"""Compile direct and repeated calls alongside public interface controls."""
from pathlib import Path
import sys
import json
import work

HERE=work.HERE
sys.path.insert(0,str(HERE.parent/"linearmul"))
import deployed


def programs():
    out={}
    for k in (32,64,128):
        t,s=f"i{k}",f"i{k//2}"
        for policy in ("default","always","never"):
            source=work.definition(k,policy)
            for name,result in [("settlement",f"({t},{t},{t})"),("repeated",f"({t},{t},{t},{t})"),("drops",t)]:
                args=",".join(f"{n}:{s}" for n in "acde")
                call="a,c,d,e"
                if name=="settlement":
                    args=f"b:{t},{args},side:bool"
                    call=f"b,{call},side"
                if policy!="default" and name!="settlement":
                    continue
                out[f"{name}_{k}_{policy}"]=source+f"""
#[starknet::contract]
mod Account {{
    #[storage]
    struct Storage {{}}
    #[external(v0)]
    fn apply(self:@ContractState,{args})->{result} {{
        super::{name}({call})
    }}
}}
"""
    return out


def review(data,pins):
    deployed.check(data,pins,programs(),__file__)
    assert data["linker"]==deployed.digest(Path(deployed.__file__))


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    pins=dict(zip(sys.argv[1:3],sys.argv[3:5]))
    assert len(pins)==2
    data=deployed.build(pins,programs(),__file__)
    with Path(sys.argv[5]).open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")
    review(data,pins)
