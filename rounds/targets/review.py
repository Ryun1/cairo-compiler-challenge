"""Replay both policies and CLI boundary checks from retained data."""
import json
import statistics
import subprocess

import limits
import run


def load(name):
    return json.loads((run.HERE/(name+".json")).read_text())


def main():
    control = load("control")
    one,two = load("one"),load("two")
    if not control["control"] or one["control"] or two["control"]:
        raise ValueError("Unexpected arms")
    for data in [control,one,two]:
        run.review(data)
        if control["machine"]!=data["machine"] or control["revision"]!=data["revision"]:
            raise ValueError("Changed machine or compiler")
        for row in data["samples"]:
            expected = one["samples"][int(row["policy"]=="compact")]
            if row["programs"]!=expected["programs"]:
                raise ValueError("Program drift")
    times = [[sum(r["ns"].values()) for r in data["samples"]] for data in (one,two)]
    for group in [[0,3],[1,2]]:
        print("median ms",statistics.median(row[i] for i in group for row in times)/1e6)
    cli = load("limits")
    limits.review(cli)
    snapshots = load("snapshots")
    if cli["candidate"]!=one["revision"]["cli"] or cli["baseline"]!=snapshots["binary"]:
        raise ValueError("Wrong CLI")
    rows = snapshots["classes"]
    if len(rows)!=20 or sum(row["old"]!=row["regenerated"] for row in rows.values())!=11:
        raise ValueError("Unexpected snapshot count")
    out = subprocess.check_output(["lean","-DwarningAsError=true",run.HERE/"Policy.lean"],text=True)
    if "sorryAx" in out or any("'Policy."+key+"'" not in out for key in ("complete","feasible","minimal")):
        raise ValueError("Missing selector theorem")
    print(out)


if __name__=="__main__":
    main()
