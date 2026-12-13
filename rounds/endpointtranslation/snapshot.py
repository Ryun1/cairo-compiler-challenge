"""Capture ordinary Cairo source exclusively through the two pinned release trees."""

import json

from callers import HERE, collect, sources

OLD = ("linearmul", "27cd1388fe36bc689ceba77055f3859bc0f631bc")
NEW = ("endpoint", "44d78803adb3e088af3e6d811e6ba883bb6bc9ab")
IMAGE = HERE / "images.json"


def verify(data):
    collect.verify(data, OLD, NEW, sources())


def build():
    data = collect.build(OLD, NEW, sources())
    verify(data)
    return data


if __name__ == "__main__":
    data = build()
    with IMAGE.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=0, separators=(",", ":"))
        f.write("\n")
