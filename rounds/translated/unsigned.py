from pathlib import Path
import runpy

base=runpy.run_path(str(Path(__file__).with_name("fixtures.py")))
bench=base["bench"]


def source():
    return base["source"]((False,))


bench.source=source
if __name__=="__main__":
    bench.main()
