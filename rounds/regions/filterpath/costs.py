"""Check both instruction routes to a successful back edge for each shape."""
import json
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent

# Rows are first path then second path. Each pair is the dynamic cost
# from the loop entry through a recursive call on the same input.
ROUTES={
    "select_indices":(((26,1,2),(21,0,2)),((27,0,2),(24,0,2))),
    "select_prices":(((26,1,2),(21,0,2)),((27,0,2),(24,0,2))),
    "select_rows":(((27,0,2),(23,0,2)),((26,0,2),(23,0,2))),
    "match_positions":(((23,0,1),(20,0,1)),((24,0,1),(22,0,1))),
    "running_check":(((24,2,2),(20,0,2)),((25,0,2),(23,0,2))),
}


def lean_cost(t):
    return "⟨"+",".join(map(str,t))+"⟩"


def generated(name,prog):
    entry,rc=(28,32759) if name=="running_check" else (29,32758)
    first,second=ROUTES[name]
    out=f"namespace {name}\n"
    for arm,key in enumerate("AB"):
        words=prog[key]["words"]
        out+=f"def words{key} : List Int := {words}\n"
        out+=f"def cost{key} (b : Bool) : Cost := if b then {lean_cost(first[arm])} else {lean_cost(second[arm])}\n"
        out+=f"""theorem decoded{key} (b : Bool) :
    path words{key} {entry} {rc} b = some (cost{key} b) := by
  cases b <;> decide +kernel
"""
    out+=f"""theorem verified (bs : List Bool) :
    (∀ b, path wordsA {entry} {rc} b = some (costA b) ∧
          path wordsB {entry} {rc} b = some (costB b)) ∧
    (total costB bs).steps+2*bs.length ≤ (total costA bs).steps ∧
    (total costB bs).holes = 0 ∧
    (total costB bs).checks = (total costA bs).checks :=
  ⟨fun b => ⟨decodedA b,decodedB b⟩, every _ _ (by decide +kernel) bs⟩
#print axioms Traversal.{name}.verified
end {name}
"""
    return out


def compare(name,values,route):
    xs=[(i*37+13)%409 for i in range(values)]
    threshold={"none":0,"few":99,"half":204,"all":410}[route]
    first=sum(x>=threshold for x in xs)
    def delta(path,field):
        a,b=ROUTES[name][path]
        return a[field]-b[field]
    steps,holes,checks=[first*delta(0,f)+(values-first)*delta(1,f) for f in (0,1,2)]
    assert checks==0
    return dict(steps=steps,holes=holes,gas=100*steps+10*holes)


def review(programs):
    assert set(programs)==set(ROUTES)
    start=(HERE/"Costs.lean").read_text()+"\nnamespace Traversal\n"
    start+="set_option maxRecDepth 12000\nset_option maxHeartbeats 4000000\n"
    src=start+"\n".join(generated(n,programs[n]) for n in ROUTES)+"\nend Traversal\n"
    with tempfile.TemporaryDirectory() as folder:
        file=Path(folder)/"Verify.lean"
        file.write_text(src)
        result=subprocess.run(["lean","-M1400","-DwarningAsError=true",file],timeout=180,
                              text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        if result.returncode or "sorryAx" in result.stdout or result.stdout.count(".verified'")!=5:
            raise ValueError(result.stdout[:1200])
        print("Five pairs of CASM programs, twenty successful paths, arbitrary mixtures")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    review(json.loads((HERE/"translation.json").read_text())["programs"])
