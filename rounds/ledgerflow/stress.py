from pathlib import Path
import sys
import graphs

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"differential"))
import run

run.HERE=HERE
FIRST=917322
SEEDS=range(FIRST,FIRST+2048)
if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    control=sys.argv[1]=="control"
    run.run(Path(sys.argv[2]),"certified","certified" if control else "confluence",
            SEEDS[:1] if control else SEEDS)
