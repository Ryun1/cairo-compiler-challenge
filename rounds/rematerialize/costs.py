"""Compare independent single-call profiles to the suite and replay on public inputs."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "familycheck"))
from profile_calls import WORK, one, run
from fixtures import source


if __name__ == "__main__":
    cases = {name: one(source(), name) for name in (
        "test_search_512", "test_present_512", "test_held_512",
        "test_search_4", "test_pair_128", "test_enum_128",
    )}
    run(HERE, dict(A=WORK / "zenith", B=WORK / "rematerialize"), cases,
        sys.argv[1] if len(sys.argv) > 1 else "check")
