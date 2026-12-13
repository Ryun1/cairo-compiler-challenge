"""Observe mixed totals and observable prefix order with counters near MAX and application failures."""
import fixtures
from fixtures import HERE


def source():
    return (HERE/"effects.cairo").read_text()


fixtures.bench.source=source
if __name__=="__main__":
    fixtures.bench.main()
