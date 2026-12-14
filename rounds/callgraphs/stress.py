from pathlib import Path
import sys
import graphs

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"differential"))
import run

run.HERE=HERE
FIRST=567341
SEEDS=range(FIRST,FIRST+2048)
if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    control=sys.argv[1]=="control"
    run.run(Path(sys.argv[2]),"spectrum","spectrum" if control else "signedreturn",
            SEEDS[:1] if control else SEEDS)
