from pathlib import Path
import sys
import graphs

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"differential"))
import run

run.HERE=HERE
FIRST=817016
SEEDS=range(FIRST,FIRST+3072)
if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    control=sys.argv[1]=="control"
    run.run(Path(sys.argv[2]),"signedreturn","signedreturn" if control else "residual",
            SEEDS[:1] if control else SEEDS)
