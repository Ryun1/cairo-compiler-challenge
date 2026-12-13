"""Capture the product comparison against the exact retained linear benchmark."""

import json

from products_cases import HERE, collect, sources

NEW = ("linearmul", "27cd1388fe36bc689ceba77055f3859bc0f631bc")
IMAGE = HERE / "images.json"


def verify(data):
    collect.verify(data, collect.BASE, NEW, sources())
    previous = json.loads((collect.HERE / "images.json").read_text())
    collect.verify(previous)
    for key in ("half_32", "half_64", "half_128"):
        if data["programs"]["A"][key] != previous["programs"]["B"][key]:
            raise ValueError("unstable half-width baseline")


def build():
    data = collect.build(collect.BASE, NEW, sources())
    verify(data)
    return data


if __name__ == "__main__":
    data = build()
    with IMAGE.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=0, separators=(",", ":"))
        f.write("\n")
