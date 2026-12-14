"""Scale the same constant table search to larger literals."""
from pathlib import Path
import runpy
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"induction"))
import bench


def source():
    fixtures=runpy.run_path(str(HERE/"fixtures.py"))
    src=fixtures["source"]().split("#[test]")[0]
    for n in (1024,1536):
        t=f"array!{[j*17+5 for j in range(n)]}.span()"
        for label,k,want in [("absent",0,"None"),("first",5,"Some(0)")]:
            src+=f"#[test]\nfn test_{label}_{n}(){{assert!(search({t},{k},0)=={want});}}\n"
    bench.source=source
    return src


bench.source=source
if __name__=="__main__":
    bench.main()
