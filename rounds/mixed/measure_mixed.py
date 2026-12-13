"""Reuse the earlier interleaved reviewer with the new local graphs module."""
from pathlib import Path
import sys
import graphs

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"differential"))
import run

run.HERE = HERE
if __name__ == "__main__":
    control = sys.argv[1]=="control"
    run.run(Path(sys.argv[2]),"previous","previous" if control else "ledger",
            range(73100,73101 if control else 73356))
