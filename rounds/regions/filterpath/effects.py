"""Early exits, observable order, paired reads and the last failing tick."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"induction"))
import bench


def source():
    return (HERE/"effects.cairo").read_text()


bench.source=source
if __name__=="__main__":
    bench.main()
