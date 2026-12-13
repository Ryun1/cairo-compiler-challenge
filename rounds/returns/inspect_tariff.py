"""Confirm that the measured class retains a real call and uses the inferred interval."""
from pathlib import Path
import json
import subprocess
import sys

from bench_returns import HERE, WORK, digest, revision, ENV


def inputs():
    return {f: digest(HERE/f) for f in ("Tariff.lean","inspect_tariff.py","tariff/lib.cairo","tariff/cairo_project.toml")}


def proof():
    code = subprocess.check_output(["lean","-DwarningAsError=true",HERE/"Tariff.lean"], text=True, timeout=90)
    assert "sorryAx" not in code and "Tariff.same_storage" in code
    return code


def review(data, tariff, policy):
    assert data["inputs"] == inputs() and data["proof"] == proof()
    assert data["revisions"] == policy["revisions"]
    assert set(data["classes"]) == {"A","B"}
    for arm, trial in zip("AB",tariff["trials"][1]["samples"]):
        record = data["classes"][arm]
        measured = trial["contract"]
        assert trial["arm"] == arm
        assert len(record["sierra_program"]) == measured["sierra"]
        assert record["entry_points_by_type"] == measured["entries"]
        assert record["abi"] == measured["abi"]
        debug = record["sierra_program_debug_info"]
        name, = [n for _,n in debug["user_func_names"] if n.startswith("tariff::billing::rate")]
        assert ("narrow_result" in name) == (arm=="B")
        calls = {n for _,n in debug["libfunc_names"]}
        assert "function_call<user@"+name+">" in calls
        assert ("bounded_int_add<BoundedInt<0, 65535>, u16>" in calls) == (arm=="B")


def main(out):
    trees = {"A":WORK/"aggregate","B":WORK/"returns"}
    tools = {a:t/"target/release/starknet-compile" for a,t in trees.items()}

    def pins():
        return {a:dict(**revision(t),cli=digest(tools[a])) for a,t in trees.items()}

    data = dict(revisions=pins(),inputs=inputs(),classes={},proof=proof())
    for arm,t in trees.items():
        def compile_class(flags):
            return json.loads(subprocess.check_output([tools[arm],*flags,HERE/"tariff"],cwd=t,env=ENV,timeout=120))
        record = compile_class(["-r"])
        plain = compile_class([])
        assert all(plain[k]==v for k,v in record.items() if k!="sierra_program_debug_info")
        data["classes"][arm] = record
    assert pins()==data["revisions"]
    review(data, *(json.loads((out.parent/(n+".json")).read_text()) for n in ("tariff","compact")))
    with out.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(Path(sys.argv[1]))
