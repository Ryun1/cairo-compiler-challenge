"""Compile a driver against the same cairo-test release libraries."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "contracts"))
from link import link
from profile_cost import cycle, staking_setup


def driver(tree, exe):
    staking_setup.verify()
    return link(tree, exe, driver=HERE / "driver.rs", extra=("cairo_lang_runner",))


if __name__ == "__main__":
    driver(cycle.WORK / sys.argv[1], Path(sys.argv[2]).resolve())
