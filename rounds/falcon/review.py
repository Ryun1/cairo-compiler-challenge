"""Recheck committed Falcon receipts without rebuilding. Pass paths, or check every receipt here."""
import json
from pathlib import Path
import sys

import falcon


def main(paths):
    paths = [Path(p) for p in paths] or sorted(falcon.HERE.glob("*.json"))
    for path in paths:
        print(path.name)
        falcon.review(json.loads(path.read_text()))


if __name__=="__main__":
    main(sys.argv[1:])
