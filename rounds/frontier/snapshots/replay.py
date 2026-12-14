from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"induction"))
import bench


def source():
    return (HERE/"ignored.cairo").read_text()


bench.source = source
if __name__=="__main__":
    bench.main()
