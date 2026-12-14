"""Unmodified challenge inputs and a new multi-row accounting example."""

from host_runner import HERE

# isort: split
from compiled_pair import Compilation

LEFT = ("uporder", "16cd0d6e568ca5f4fca6442813e1cf7173016d7b")
RIGHT = ("orderjoins", "72e1ca6779bb528bdc9c5fef869da64b1c6f9aa3")


def programs():
    source = HERE.parents[1] / "workloads"
    return {
        "consumer": (source / "consumer/src/lib.cairo").read_text(),
        "division": (source / "division.cairo").read_text(),
        "hash": (source / "hash.cairo").read_text(),
        "fib_array": (HERE / "fib_array.cairo").read_text(),
        "invoice": (HERE / "invoice.cairo").read_text(),
    }


def suite():
    return Compilation(LEFT, RIGHT, programs(), HERE / "programs.json.gz")


if __name__ == "__main__":
    suite().build()
