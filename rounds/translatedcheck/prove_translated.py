"""Derive and check symbolic obligations against each checked arithmetic source."""

from collections import Counter, defaultdict

from laws import CASES, HERE, TYPES
from run_translated import SUITE

# isort: split
from compiled_pair import image
from layouts import Module, ensure
from linear_sierra import Linear, render
from proofs import check_lines

REL = {"==": "=", "!=": "≠", "<": "<", ">": ">", "<=": "≤", ">=": "≥"}


def predicate(cond, terms):
    return f"{terms[cond[0]]}{REL[cond[1:-1]]}{terms[cond[-1]]}"


def specification(name, case, signed):
    """Translate the source language separately from the numeric Sierra."""
    terms = dict(zip("abcd", "abcd", strict=True))
    x, y = f"({case.first})", f"({case.second})"

    def checked(z, ok, tag):
        op = "add" if "+" in z else "sub"
        low = (
            tag
            if case.mode == "tagged"
            else op + (" Underflow" if signed else " Overflow")
        )
        high = tag if case.mode == "tagged" else op + " Overflow"
        return f'(if {z}<lo then .panic "{low}" else if hi<{z} then .panic "{high}" else {ok})'

    def finish(v):
        late = " ∧ ".join(predicate(c, dict(terms, x=v, y=y)) for c in case.late)
        return checked(
            y, f'(if {late} then .panic "{name}" else .pair {v} {y})', "second"
        )

    if case.mode == "wrapped":
        formula = f"(if {x}<lo then {finish(f'({x}+(hi-lo+1))')} else if hi<{x} then {finish(f'({x}-(hi-lo+1))')} else .pair {x} d)"
    else:
        formula = checked(x, finish(x), "first")
    for condition in reversed(case.early):
        formula = (
            f'(if {predicate(condition, terms)} then .panic "entry" else {formula})'
        )
    return formula


def recover(d):
    claims = defaultdict(set)
    paths = Counter()
    for t in TYPES:
        module = "checks_" + t
        for arm in "AB":
            raw = image(d, arm, module)
            g = Linear(raw, t)
            folded = Linear(raw, t, both_tags=False)
            for name in CASES:
                terms = g.root(f"{module}::{module}::{name}_{t}", "abcd")
                folded.root(f"{module}::{module}::{name}_{t}", "abcd")
                formula, n = render(t, terms)
                paths[arm, t, name] = n
                claims[t[0], name].add(formula)
            ensure(g.visited == set(range(len(g.code))), "uninterpreted statements")
            print("constant-filtered", arm, t, len(g.visited - folded.visited))
    return claims, paths


def obligations(claims):
    for (sign, name), forms in claims.items():
        spec = specification(name, CASES[name], sign == "i")
        limits = "lo<0 ∧ lo+hi= -1" if sign == "i" else "lo=0 ∧ hi≥0"
        for i, expr in enumerate(sorted(forms)):
            thm = f"typed_{name}_{sign}_{i}"
            body = f"""
theorem {thm} (a b c d lo hi : Int)
    (_limits : {limits})
    (_bounds : (lo≤a ∧ a≤hi) ∧ (lo≤b ∧ b≤hi) ∧ (lo≤c ∧ c≤hi) ∧ (lo≤d ∧ d≤hi)) :
    ({spec} : Arithmetic.Value) = {expr} := by
  repeat' first | rfl | omega | split | congr 1

#print axioms {thm}
"""
            yield thm, body


def summarize(data, paths):
    metrics = Counter()
    for ty in TYPES:
        key = "checks_" + ty
        before, after = [image(data, k, key) for k in "AB"]
        for name in CASES:
            method = f"{key}::{key}::{name}_{ty}"
            words = []
            for raw in (before, after):
                j = Module(raw).function(method).ordinal
                words.append(raw["entries"][j + 1][2] - raw["entries"][j][2])
            metrics[
                "smaller"
                if words[1] < words[0]
                else "larger"
                if words[1] > words[0]
                else "equal"
            ] += 1
            n = [paths[k, ty, name] for k in "AB"]
            print(f"{name}_{ty} words", *words, "paths", *n)
    print("methods", dict(metrics))


def prove(data):
    claims, paths = recover(data)
    summarize(data, paths)
    goals = dict(obligations(claims))
    print(
        "paths",
        {k: sum(n for (arm, _, _), n in paths.items() if arm == k) for k in "AB"},
        "unique goals",
        len(goals),
        flush=True,
    )
    print(
        "changed methods",
        [name + "_" + t for (t, name), forms in claims.items() if len(forms) > 1],
    )
    preface = (
        HERE / "Arithmetic.lean"
    ).read_text() + "\nset_option maxHeartbeats 4000000\n"
    items = list(goals)
    for offset in range(0, len(items), 12):
        group = items[offset : offset + 12]
        check_lines(
            preface + "".join(goals[x] for x in group),
            set(group) | {"Arithmetic.near", "Arithmetic.modulo"},
        )
        print("proved", group[-1], flush=True)


if __name__ == "__main__":
    prove(SUITE.read())
