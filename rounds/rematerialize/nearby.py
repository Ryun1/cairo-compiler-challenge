"""Exercise the previously unmeasured sizes near the literal cutoff."""
import fixtures
import bench


def source():
    old = fixtures.SIZES
    try:
        fixtures.SIZES = (5,6,7,9,10,11,12,13,14,15)
        return fixtures.source()
    finally:
        fixtures.SIZES = old


bench.source = source
if __name__ == "__main__":
    bench.main()
