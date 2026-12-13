"""Recheck the pinned recordings, source generator, arithmetic and CASM translations."""
import json

import run
import translate
import core
import signature

BASE = "0068638b66b764fbbace91b2090c4d75f74df4ce"
FIRST = "b8927d6d0a690990b2603bf36985d92e7f6e9253"


def load(name):
    return json.loads((run.HERE/(name+".json")).read_text())


def check_series(first, expected, repeat=None):
    data = load(first)
    if repeat and data != load(repeat):
        raise ValueError(f"Unstable repeat {first}")
    if [data["revisions"][arm]["commit"] for arm in "AB"] != [BASE, expected]:
        raise ValueError("Wrong compiler pair")
    return data


def main():
    control = check_series("control",BASE)
    if run.verify(control):
        raise ValueError("Same-code differences")
    run.review(control)
    measured = check_series("one",FIRST,"two")
    run.review(measured)
    if control["samples"][0] != measured["samples"][0]:
        raise ValueError("Control drift")
    signature.review(check_series("sig",FIRST,"sig-repeat"))
    changes = core.review(check_series("core",FIRST))
    print("corelib changes",len({row[0] for row in changes}))
    for row in changes:
        if row[2] < row[3]:
            print("increase",*row)
    checked = load("checked")
    if checked["compiler"]["commit"] != FIRST:
        raise ValueError("Wrong translation compiler")
    translate.review(checked)
    print(checked["proof"])


if __name__ == "__main__":
    main()
