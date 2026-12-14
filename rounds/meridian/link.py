"""Bind identical class and account driver sources to the release image."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"assembly"))
import consumers

PIN="482fea4d1d22856919776b4846aa75bc0b1a82f9"

if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    consumers.PIN=PIN
    data=consumers.build("meridian")
    data["launcher"]=consumers.digest(Path(__file__))
    with Path(sys.argv[1]).open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write("\n")
