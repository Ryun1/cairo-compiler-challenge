"""Exercise the last-reader rule on real projects and incremental edits."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "regions/ownedblocks"))
from evaluate import Comparison

ROUND = Comparison(
    HERE,
    ("zenith", "077c9d25b74e223da48ee043f0045641bb8dd9e6"),
    ("lastedge", "76eda24732cb0a6aa9845ef0d2411fbfc2ed6ed4"),
    "movement",
    {"LastEdge": ("reads", "upper", "exact_count", "conservative")},
)

if __name__ == "__main__":
    ROUND.main()
