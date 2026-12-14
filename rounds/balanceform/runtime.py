from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"balanceplan"))
shared=runpy.run_path(str(HERE.parent/"balanceplan/runtime.py"))
RIGHT=("balanceform","d1e8c021da4212f01f855c4bcda151f185a98dd3")

if __name__=="__main__":
    rows=shared["main"](sys.argv[1] if len(sys.argv)>1 else "check", HERE, RIGHT)
    earlier=shared["main"]("check")
    assert all(x[:3]==y[:3] for x,y in zip(rows,earlier,strict=True))
