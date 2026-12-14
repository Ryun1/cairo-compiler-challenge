"""Check paired VM receipts, symbolic machine paths and target policies."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import certificate
import emit
import state
import run
from run import HERE, ROOT, digest

sys.path.insert(0, str(HERE.parent / "bytestream"))
import checks

PINS = dict(A="702024c5849cb95741915d1a7fbb9bccea080516",
            B="16be9482f9227480dea1473c716fbb8557bb5ecb",
            C="0ccce99177627856084f4ab51e6a6c623e92a364",
            D="983dbfadb7f4f017b8baac9da60b152d067bf3ee")
TREES = dict(A="spanproof", B="dynamic", C="splitstrict", D="frameproof")
STAGES = {"projection": ("AB", (72, 73, 59, 32), (809, 1739)),
          "strict": ("BC", (62, 95, 74, 41), (792, 1665)),
          "field": ("CD", (54, 54, 35, 53), (784, 1608))}
FIELDS = ["steps", "gas", "holes", "builtin.range_check_builtin"]


def load(name):
    return checks.load(HERE, name)


def sources():
    names = ('state.py', 'review.py', 'emit.py', 'certificate.py', 'paths.py', 'target.rs', 'assemble.rs',
             'Splits.lean', '../spanproof/Slices.lean', '../translation/capture.py',
             '../translation/assembly.py', '../runtime128/wrapper.py', '../runtime128/check_site.py',
             '../bytestream/checks.py', '../flow/core.py', '../language/examples.py')
    return {n:digest(HERE/n) for n in names}


def trial():
    pilot = load("pilot")
    assert pilot["sources"] == run.sources()
    prior = load("projection-results")
    for group, rows in pilot["negative_width_pilot"].items():
        assert rows["spanproof"] == {
            n:r for n,r in prior["samples"]["A"]["vm"].items() if n.startswith(group+"::")}
        changes = list(run.diff(rows["spanproof"], rows["dynamic"]))
        more = [d for d in changes if d[3] > d[2]]
        assert len(more) == dict(pieces=13, packets=0, solo=1)[group]
        assert all(k == "holes" for _, k, *_ in more)
    key = "solo::solo::case_width"
    assert pilot["negative_width_pilot"]["solo"]["dynamic"][key]["holes"] == 9
    assert prior["samples"]["A"]["vm"][key] == prior["samples"]["B"]["vm"][key]
    assert prior["samples"]["B"]["vm"][key]["holes"] == 6


def sizes(sample):
    return tuple(sample["contract"][k] for k in ("sierra", "bytecode"))


def compare():
    revisions, libraries, samples = {}, {}, {}
    lang = checks.load(HERE.parent / "spanproof", "language")["samples"][1]["vm"]
    suite = checks.load(HERE.parent / "spanproof", "core")["abba"][1]
    for stage, (arms, counts, size) in STAGES.items():
        data = load(stage + "-results")
        changes = run.review(data, [PINS[k] for k in arms])
        observed = checks.stats(stage, changes)
        assert observed == {field:(n, 0) for field,n in zip(FIELDS,counts) if n}
        for label, k in zip("AB", arms, strict=True):
            assert revisions.setdefault(k, data["revisions"][label]) == data["revisions"][label]
            assert libraries.setdefault(k, data["libraries"][label]) == data["libraries"][label]
            assert samples.setdefault(k, data["samples"][label]) == data["samples"][label]
        assert sizes(data["samples"]["B"]) == size
        broad = load(stage + "-language")
        core = load(stage + "-core")
        assert broad["revisions"] == core["revisions"] == data["revisions"]
        assert broad["source"] == checks.sha(checks.examples.source()) and broad["application"]
        assert broad["samples"][0]["vm"] == lang and len(lang) == 146
        assert core["abba"][0] == suite
        observed = checks.stats("language", checks.measure.verify(broad))
        expected = {"projection": {"steps": (5,0), "gas": (6,0), "holes": (5,0), "builtin.range_check_builtin": (4,0)}}
        assert observed == expected.get(stage, {})
        assert checks.stats("core", checks.core.review(core)) == {}
        lang, suite = broad["samples"][1]["vm"], core["abba"][1]
    assert sizes(samples["A"]) == (834, 1840)
    combined = checks.stats("combined", list(run.diff(samples["A"]["vm"], samples["D"]["vm"])))
    assert combined == dict(zip(FIELDS, [(148,0), (149,0), (117,0), (86,0)]))
    return revisions, libraries


def verify_image(image, metrics, frame):
    proof = certificate.check(image, frame=frame)
    assert proof == image["proof"] and proof["words"] == metrics["words"]
    assert checks.sha(image["casm"]) == metrics["casm"]
    assert checks.sha(image["named"]) == metrics["sierra"]
    assert image["source"] == metrics["source"]
    assert image["sierra"] == metrics["raw"]
    # A single corrupted bytecode word, skipped entry or altered hint
    # must fail independently of the retained human-readable assembly.
    def reject(bad):
        try:
            certificate.check(bad, frame=frame)
        except AssertionError:
            return
        raise AssertionError("corrupted artifact accepted")
    for j in range(len(image["raw"])):
        words = image["raw"].copy()
        words[j] ^= 1
        reject(dict(image, raw=words))
    reject(dict(image, entries=image["entries"][1:]))
    reject(dict(image, metadata=image["metadata"]+"!"))


def artifacts(revisions, libraries, rebuild):
    assert (HERE / "chunks.cairo").read_text().startswith((HERE / "sample.cairo").read_text())
    reports = {}
    for k in revisions:
        row = reports[k] = load("emitted-" + k)
        assert row["revision"] == revisions[k]
        assert row["caps"]["libraries"] == libraries[k]
        if rebuild:
            assert emit.collect(ROOT / TREES[k], k, row) == row
        for n, m in row["metrics"].items():
            assert digest(HERE / f"{n}.cairo") == m["source"]
        verify_image(row["projection"], row["metrics"]["sample"], False)
        if k == 'D':
            verify_image(row["frame"], row["metrics"]["frame"], True)
        proof = row["projection"]["proof"]
        faults = [a for v in proof["functions"].values() for a in v["omitted_rc"].values()]
        print(k, "words", proof["words"], "RC counterexamples", sum(v is not None for v in faults),
              "of", len(faults))
        assert (sum(v is not None for v in faults), len(faults)) == {
            "A": (12, 18), "B": (9, 12), "C": (7, 8), "D": (7, 8)}[k]
        static = row["metrics"]["chunks"]["ops"]
        baseline = reports["A"]["metrics"]["chunks"]["ops"]
        for name in ("different", "nonzero", "changed", "live", "count_only"):
            assert static[name] == baseline[name]
        for name in ("decode", "vectors", "list"):
            assert row["metrics"]["trial"]["ops"][name] == reports["A"]["metrics"]["trial"]["ops"][name]
        caps = row["caps"]["outputs"]
        assert caps["full"] == {n:row["metrics"][n]["sierra"] for n in ("sample","frame")}
        assert caps["array_snapshot_pop_front"] == reports["A"]["caps"]["outputs"]["full"]
        if k in "CD":
            assert caps["u32_eq"] == reports["B"]["caps"]["outputs"]["full"]
        if k == 'D':
            for op in ('u32_to_felt252','felt252_sub','felt252_is_zero'):
                assert caps[op] == reports['C']['caps']['outputs']['full']
            assert row['projection']['raw'] == reports['C']['projection']['raw']
    assert [reports[k]["projection"]["proof"]["words"] for k in "ABCD"] == [287, 208, 168, 168]
    assert [reports[k]["metrics"]["frame"]["words"] for k in "ABCD"] == [129, 129, 94, 34]
    assert reports["D"]["frame"]["proof"] == dict(words=34, paths=3, ap=9)


def main():
    assert __debug__
    assert load("source-pins") == sources()
    trial()
    revisions, libraries = compare()
    artifacts(revisions, libraries, "--rebuild" in sys.argv)
    if 'D' in revisions:
        receipt = load("state")
        observed = checks.stats("state", state.review(receipt, revisions))
        assert observed == dict(zip(FIELDS,[(5,0), (5,0), (3,0), (4,0)]))
        assert [receipt["metrics"][k]["words"] for k in "AB"] == [292,237]
        if "--rebuild" in sys.argv:
            current = state.collect(dict(A=ROOT/TREES["C"],B=ROOT/TREES["D"]))
            assert all(current[k] == receipt[k] for k in current if k != "machine")
    with TemporaryDirectory() as d:
        path = Path(d) / "Splits.lean"
        path.write_text((HERE.parent / "spanproof/Slices.lean").read_text() +
                        (HERE / "Splits.lean").read_text())
        checks.lean(path, 21)


if __name__ == "__main__":
    main()
