"""Bind the unchanged independent Sierra and VM oracle to the new compiler pair."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"translatedcheck"))
import run_translated as runner
from prove_translated import prove
from compiled_pair import Compilation
from compare_user import load

PREVIOUS=runner.SUITE
runner.SUITE=Compilation(
    PREVIOUS.candidate,
    ("guardtails","c7ec31b1e335a487c3e5d1d0c209bb57160cebaf"),
    runner.INPUTS,HERE/"programs.json.gz")
runner.HERE=HERE


def check():
    data=runner.SUITE.read()
    old=PREVIOUS.read()
    for field in ("programs","names","revisions"):
        if data[field]["A"]!=old[field]["B"]:
            raise ValueError("Unexpected baseline drift in "+field)
    prove(data)


if __name__=="__main__":
    if len(sys.argv)==2 and sys.argv[1]=="prove":
        check()
    else:
        runner.main()
