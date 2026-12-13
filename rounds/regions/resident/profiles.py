"""Classify pre-existing runner snapshot failures without modifying any fixture."""
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
BASE = "c840735f2b1d6b4fae4e3cc8208b0465ed76a32e"
NAMES = ("major_test_cases","profiling")
PREFIX = "profiling::test::profiling::"


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def inspect(path):
    text=path.read_text()
    failed=re.findall(r"^test (.+?) \.\.\. FAILED$",text,re.M)
    assert sorted(failed)==[PREFIX+t for t in NAMES],failed
    passed=sorted(re.findall(r"^test (.+?) \.\.\. ok$",text,re.M))
    cases={}
    for case in NAMES:
        tail=text.split("---- "+PREFIX+case+" stdout ----",1)[1]
        report=tail[tail.index('Test "'):].split("\nSummary:",1)[0]
        report=re.sub(r"^In .*/crates/cairo-lang-runner/", "In crates/cairo-lang-runner/",report,flags=re.M)
        entries=re.findall(r'^Test "(.+?)" failed\.$',report,re.M)
        assert len(entries)==(2 if case==NAMES[0] else 1),entries
        assert "Output tag 'expected_profiling_info' does not match:" in report
        cases[case]=dict(lines=len(report.splitlines()),sha256=sha(report),tests=entries)
    return dict(failures=cases,passed=passed)


def verify(path):
    data=json.loads(path.read_text())
    assert data["base"]==BASE
    assert data["script"]==sha(Path(__file__).read_text())
    assert data["A"]["failures"]==data["B"]["failures"]
    a,b=(set(data[k]["passed"]) for k in "AB")
    assert a < b
    assert b-a=={"resident::test::wrapper_matches_full_assembly",
                 "casm_run::test::default_and_mutable_prepared_runs_stay_independent"}
    print("unchanged failures",data["A"]["failures"], "passed",len(a),len(b))
    return data


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    if len(sys.argv)>1:
        base,candidate,revision,dest=sys.argv[1:]
        data=dict(base=BASE,candidate=revision,script=sha(Path(__file__).read_text()),
                  A=inspect(Path(base)),B=inspect(Path(candidate)))
        path=Path(dest)
        with path.open("x") as fp:
            json.dump(data,fp,sort_keys=True,indent=2)
            fp.write("\n")
    else:
        path=HERE/"profiles.json"
    verify(path)
