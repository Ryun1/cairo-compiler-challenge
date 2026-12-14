from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"batchcheck"))
from reductions import gate,proof

if __name__=="__main__":
    proof(["regions/advance/Advance","loopfamily/Family"],
          ["Family.unique","Family.disjoint","Family.sequence","Family.cursor"])
    d=gate(HERE,"rangecursor",["7c6cc792ad8e6376cd7b2fd8fdb0d2e966dc99dc",
        "7f05bb25bf5b3e0b004217c3f461c900ab2da9cd"],231,{"ranges":("rangefor/fixtures.py",249),
        "cursor":("rangecursor/fixtures.py",204)})
    assert sum(k=="steps" and y<x for _,k,x,y in d)==188
    assert ("cases::cases::test_debit_226","steps",205200,8236) in d
