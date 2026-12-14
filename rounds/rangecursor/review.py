from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"batchcheck"))
from reductions import gate,proof

if __name__=="__main__":
    proof(["regions/advance/Advance","rangecursor/Cursor"],
          ["RangeCursor.guarded","RangeCursor.progress","RangeCursor.read"])
    d=gate(HERE,"rangefor",["fca6bb064e78a9a06687e6a9bbff204e1942d78b",
        "7c6cc792ad8e6376cd7b2fd8fdb0d2e966dc99dc"],204,{"ranges":("rangefor/fixtures.py",249)})
    assert sum(k=="steps" and y<x for _,k,x,y in d)==119
    assert [(n,x,y) for n,k,x,y in d if k=="gas" and y>x]==[("cases::cases::test_terminal_27",7290,7300)]
