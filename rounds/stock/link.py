"""Bind identical class and account driver sources to the release image."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"assembly"))
import consumers

PIN="5972a12ede7ef3e197da187f10c5ff20ca47278b"

if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    consumers.PIN=PIN
    data=consumers.build("base")
    data["launcher"]=consumers.digest(Path(__file__))
    with Path(sys.argv[1]).open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
