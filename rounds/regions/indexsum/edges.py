"""Adversarial callers and counter boundaries for checked-index reductions."""
import fixtures
from fixtures import HERE

def source():
    src=(HERE/"edges.cairo").read_text()
    return src.replace("REV",fixtures.fixture("basic")
        .replace("indexed_basic","reverse")
        .replace("total += amount;","total = amount + total;"))

fixtures.bench.source=source
if __name__=="__main__":
    fixtures.bench.main()
