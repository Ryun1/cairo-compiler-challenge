from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"batchcheck"))
from reductions import gate,proof

if __name__=="__main__":
    proof(["signed/Signed","charges/Charges","charges/Monotone","rangefor/Visits"],
          ["Charges.bounded","RangeFor.constructor","RangeFor.pop","RangeFor.visits","RangeFor.loop"])
    d=gate(HERE,"charges",["eeba8580cb17838990a788393f29deb5fb2f81d8",
        "fca6bb064e78a9a06687e6a9bbff204e1942d78b"],249)
    assert ("cases::cases::t_net_256","steps",12719,8138) in d
    for name in ("gas","steps","builtin.range_check_builtin"):
        assert sum(k==name and y<x for _,k,x,y in d)==96
        assert sum(k==name and y>x for _,k,x,y in d)==20
