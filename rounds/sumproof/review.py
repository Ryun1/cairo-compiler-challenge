"""Replay the fixed-width experiment and generate exact Lean certificates."""
import argparse
from collections import Counter
import copy
import json

import collector
from math_review import HERE, PAIRS, prove
from math_review import check_pair, require
from replay import Program, exercise
from sierra_check import check_graph, compare_words


def validate(data):
    require(data["cases"]==collector.sources(),"unexpected sources")
    require(data["sources"]=={p:collector.digest(HERE/p) for p in collector.SOURCES},
            "capture source changed")
    require(set(data["programs"])==set(collector.TREES),"different compiler pair")
    for arm,sha in collector.COMMITS.items():
        require(data["revisions"][arm]["commit"]==sha,"wrong compiler revision")
        require(set(data["programs"][arm])==set(data["cases"]),"missing program")
    expected = [collector.sample(arm,data["programs"][arm]) for arm in "ABBA"]
    require(expected==data["samples"],"sample digest changed")


def inspect(i,j,a,b):
    f,g,cold = check_graph(i,j,a,b)
    p = Program(2**i,2**j,g,b,cold)
    compare_words(p,f,a,b,cold)
    return p


def reject(i,j,a,b,p):
    changed = []
    for idx,old,new in [
            (22,"[36], [37]","[37], [36]"),
            (26,"[37], [36]","[36], [36]"),
            (53,"[3], [15]","[3], [3]"),
            (65,"([17])","([15])"),
            (68,"[4], [3]","[4], [15]")]:
        # Include a commuted multiplication. The checker accepts only
        # the reviewed encoding, even for an equivalent operation.
        source = b["sierra"].splitlines()
        locs = [k for k,s in enumerate(source) if s.startswith("return(") or
                (s.startswith("[") and "](" in s and "]@F" not in s)]
        k = locs[p.fn.start+idx]
        require(old in source[k],"edit target changed")
        source[k] = source[k].replace(old,new,1)
        changed.append(dict(b,sierra="\n".join(source)+"\n"))
    changed.append(dict(b,hints=b["hints"].replace("LinearSplit","WrongSplit",1)))
    damaged = copy.deepcopy(b)
    damaged["trace"][p.fn.start+15][4][0][0][1][0] = "[ap + -2] - [ap + -1]"
    changed.append(damaged)
    for pos in (p.pc(11),p.pc(5)+4,p.cold,p.cold+8):
        words = b["words"].copy()
        words[pos] ^= 1
        changed.append(dict(b,words=words))
    for candidate in changed:
        try:
            inspect(i,j,a,candidate)
        except ValueError:
            pass
        else:
            raise ValueError("accepted graph, cold-loop, hint or binding edit")
    return len(changed)


def proof(name,p,full):
    image = "image_"+name
    goal = "checked_"+name
    raw = p.words[p.start:p.stop]
    args = [p.elem,p.t,p.start,p.reject[18],p.reject[28],p.reject[42],p.reject[68],
            p.first_credit,p.charge,p.later_credit,raw]
    lines = [f"def {image} : Image := ⟨"+",".join(map(str,args))+"⟩",
             f"theorem {goal} : Certificate {image} := certificate _ (by decide +kernel)",
             f"#print axioms {goal}"]
    # Every position on one image per encoding family, with a subset
    # for each other pair covering the gate constants, RC words,
    # relative branches, operand sources, loop stride and final cast.
    positions = {0,3,4,7,11,17,21,25,26,27,28,29,31,len(raw)-1,
                 p.header-p.start-1,p.header-p.start,p.header-p.start+11,
                 p.header-p.start+16,p.header-p.start+17,p.header-p.start+23,
                 p.header-p.start+25,p.header-p.start+26}
    if full:
        positions = set(range(len(raw)))
    for k in sorted(positions):
        bad = raw.copy()
        bad[k] ^= 1
        lines.append(f"example : ({{ {image} with words := {bad} }} : Image).valid = false"
                     " := by decide +kernel")
    return lines,goal,len(positions)


def review(data):
    validate(data)
    source = [(HERE/"Bridge.lean").read_text(),"namespace Checked.Reduction",
              "set_option maxRecDepth 8192","set_option maxHeartbeats 4000000"]
    goals = []
    stats,tests = Counter(),Counter()
    for i,j in PAIRS:
        name = collector.label(i,j)
        a,b = [data["programs"][arm][name] for arm in "AB"]
        p = inspect(i,j,a,b)
        stats["rejected_artifacts"] += reject(i,j,a,b,p)
        stats.update(exercise(p))
        tests.update(check_pair(i,j))
        code,goal,edits = proof(name,p,(i,j) in ((32,64),(64,128)))
        source.extend(code)
        goals.append(goal)
        stats["rejected_words"] += edits
        stats["covered_words"] += p.stop-p.start
        stats["original_words"] += len(a["words"])
        stats["candidate_words"] += len(b["words"])
    source.append("end Checked.Reduction")
    result = prove("\n".join(source)+"\n",goals)
    return dict(pairs=len(goals),compiled=stats,arithmetic=tests,proof_sha256=result)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild",action="store_true")
    args = parser.parse_args()
    retained = json.loads((HERE/"receipt.json").read_text())
    if args.rebuild:
        require(collector.series()==retained,"compiler rebuild differed")
    print(json.dumps(review(retained),indent=2,sort_keys=True))
