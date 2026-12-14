from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"batchcheck"))
from reductions import gate,proof

if __name__=="__main__":
    proof(["signed/Signed","charges/Charges","weights/Linear"],
          ["Weights.erase","Weights.zero","Weights.same","Weights.fieldEq","Weights.row"])
    d=gate(HERE,"charges",["eeba8580cb17838990a788393f29deb5fb2f81d8",
        "fe1f47b902a1ff7b9b4000daf3b1551ba8abfd3f"],187)
    assert ("cases::cases::case_maximum_256","steps",9270,6720) in d
    assert len(d)==72 and all(y<x for _,_,x,y in d)
