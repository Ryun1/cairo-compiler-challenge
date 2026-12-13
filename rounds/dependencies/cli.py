"""Run the unchanged budget regression suite on the incremental compiler revision."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"targets"))
import limits

limits.TREE = limits.WORK/"policy"
limits.CLI = limits.TREE/"target/release/starknet-compile"
limits.PIN = "dbac1baf76208a1f0be083f61570b9215d7bce1a"


def review():
    original = json.loads((HERE.parent/"targets/limits.json").read_text())
    data = json.loads((HERE/"limits.json").read_text())
    limits.review(data)
    candidate = json.loads((HERE/"one.json").read_text())["revisions"]["B"]
    if data["candidate"]!=candidate["cli"]:
        raise ValueError("Different compiler")
    for key in ("runs","programs","baseline","script"):
        if data[key]!=original[key]:
            raise ValueError("Changed CLI result "+key)


if __name__=="__main__":
    if sys.argv[1:]==["review"]:
        review()
    else:
        limits.main()
