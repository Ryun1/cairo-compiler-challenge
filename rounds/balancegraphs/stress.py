from pathlib import Path
import sys
import graphs

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"differential"))
import run

run.HERE=HERE
FIRST=1570117
SEEDS=range(FIRST,FIRST+512)
if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    control=sys.argv[1]=="control"
    run.run(Path(sys.argv[2]),"zenith","zenith" if control else "balanceform",
            SEEDS[:1] if control else SEEDS)
