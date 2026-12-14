import runpy
from pathlib import Path
HERE=Path(__file__).resolve().parent
base=runpy.run_path(str(HERE.parent/"balanceplan/review.py"))
if __name__=="__main__":
    base["check"](HERE,"d1e8c021da4212f01f855c4bcda151f185a98dd3")
    base["proof"](["balanceform/Linear"],["Linear."+n for n in ("expand","merge","replay","bound","debit")])
