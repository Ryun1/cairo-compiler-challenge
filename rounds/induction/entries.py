"""Recheck external entry requirements on the guarded arithmetic compiler."""
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent



def review(data):
    previous = json.loads((HERE.parent/"builtins/entries.json").read_text())
    for name in ("inputs","entries","jezero","driver","sources"):
        if data[name]!=previous[name]:
            raise ValueError("Changed entry comparison "+name)
    for case,entries in data["entries"].items():
        print(case,len(entries),[name for name,row in entries.items() if "pedersen" in row["builtins"]])


def main():
    sys.path.insert(0,str(HERE.parent/"builtins"))
    import inspect_classes as inspect
    tree = inspect.WORK/"induction"
    pin = inspect.revision(tree)
    with tempfile.TemporaryDirectory(dir=inspect.WORK) as tmp:
        root = Path(tmp)
        inputs = inspect.classes.prepare(inspect.WORK.parents[1]/"starknet-zig",root)
        rows = inspect.run(tree,root,root)
    if inspect.revision(tree)!=pin:
        raise ValueError("Changed compiler")
    data = dict(compiler=pin,inputs=inputs,entries=rows,jezero=inspect.classes.PIN,
                driver=inspect.digest(Path(inspect.__file__)),sources=inspect.classes.local())
    review(data)
    with Path(sys.argv[1]).open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
