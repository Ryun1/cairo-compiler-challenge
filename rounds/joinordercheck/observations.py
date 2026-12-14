"""Compare release methods on signed bounds and all weak orderings of triples."""

from collections import Counter
from contextlib import contextmanager

from compiled_pair import image
from joins import METHODS, PAIR, cases, expected
from pins import SUITE

# isort: split
import replay_order as replay
from adverse import normalized


@contextmanager
def bindings():
    prior = replay.methods, replay.PAIR, replay.expected
    try:
        replay.methods = lambda _: METHODS
        replay.PAIR = PAIR
        replay.expected = expected
        yield
    finally:
        replay.methods, replay.PAIR, replay.expected = prior


def run(data):
    stats = {"changed": Counter(), "control": Counter()}
    with bindings():
        for key in data["inputs"]:
            ty = key.split("_")[1]
            a, b = (image(data, k, key) for k in "AB")
            left, right = [replay.bind(ty, m) for m in (a, b)]
            rows = list(cases(ty))
            for name in METHODS:
                x, y = left[name], right[name]
                try:
                    changed = normalized(a, x) != normalized(b, y)
                    details, example = replay.compare(ty, name, x, y, rows, False)
                except Exception as exc:
                    raise ValueError("while testing " + name + "_" + ty) from exc
                kind = "changed" if changed else "control"
                stats[kind].update(details)
                print(
                    name + "_" + ty,
                    kind,
                    details["words_A"],
                    details["words_B"],
                    details["faster"],
                    details["slower"],
                    details["less_rc"],
                    details["more_rc"],
                    example,
                    flush=True,
                )
    for kind, s in stats.items():
        print(kind, dict(sorted(s.items())), flush=True)
    print(
        "module words",
        [
            sum(len(raw["words"]) for raw in data["programs"][arm].values())
            for arm in "AB"
        ],
    )


if __name__ == "__main__":
    run(SUITE.read())
