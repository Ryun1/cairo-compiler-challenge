"""Optional kernel replay of every pre-fusion path in the 16/32-term callers."""

import argparse
import json

from images_drift import Bill, require
from invoices import IMAGE, NEW, OLD, collect, sources
from prove_drift import prove


def main(data, only):
    collect.verify(data, OLD, NEW, sources())
    paths = 0
    for key in sorted(data["inputs"]):
        if only and key != only:
            continue
        a, b = (Bill(key, data["programs"][arm][key], arm == "B") for arm in "AB")
        if a.keep <= 8:
            continue
        require(a.spine and b.keep == 1, "unexpected long case")
        # Split only the generated theorem file. Each theorem executes
        # the full prefix and return from PC 0, with all checks intact.
        stride = 3 if a.keep == 32 else 6
        count = 1 + 2 * a.keep
        for i in range(0, count, stride):
            end = min(count, i + stride)
            templates, n = prove([(key, a, b)], range(i, end))
            require(templates == 1 and n == end - i, "wrong obligation count")
            paths += n
            print(key, i, end, flush=True)
    require(paths > 0 and (only is not None or paths == 392), "coverage")
    print("large original paths", paths)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only")
    main(json.loads(IMAGE.read_text()), parser.parse_args().only)
