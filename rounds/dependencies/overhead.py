"""Measure the final optional mode directly against plain compilation in the same binary."""
import json
from pathlib import Path
import statistics
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"targets"))
import run

run.PIN = "dbac1baf76208a1f0be083f61570b9215d7bce1a"
run.TREE = run.WORK/"policy"
run.EXE = run.WORK/"policy-classes"
run.CLI = run.TREE/"target/release/starknet-compile"


def review():
    prior = json.loads((HERE/"one.json").read_text())
    observations = []
    for name in ["plain","first","second"]:
        data = json.loads((HERE/(name+".json")).read_text())
        if data["control"]!=(name=="plain") or data["revision"]!=prior["revisions"]["B"]:
            raise ValueError("Mismatched compiler")
        if data["machine"]!=prior["machine"]:
            raise ValueError("Changed machine")
        run.review(data)
        observations.append(data["samples"])
        for row in data["samples"]:
            if row["policy"]=="compact" and row["programs"]!=prior["samples"][0]["programs"]:
                raise ValueError("Changed output")
            if row["policy"]=="default" and row["programs"]!=observations[0][0]["programs"]:
                raise ValueError("Changed default")
    for key in ["total","erc20","storage_maps","sha256","blake2s","packet_both","recur_both"]:
        def read(row):
            return (sum(row["ns"].values()) if key=="total" else row["ns"][key])/1e6
        ctrl = list(map(read,observations[0]))
        noise = max(max(ctrl)/min(ctrl)-1,0.03)
        pairs = [(read(rows[a]),read(rows[b])) for rows in observations[1:] for a,b in [(0,1),(3,2)]]
        x,y = map(statistics.median,zip(*pairs))
        print(key,round(x,2),round(y,2),round(100*(y/x-1),1),"noise",round(100*noise,1),
              "clear increase",all(b>a*(1+noise) for a,b in pairs))


if __name__=="__main__":
    if sys.argv[1:]==["review"]:
        review()
    else:
        run.main()
