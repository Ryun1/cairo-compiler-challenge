"""Compare ordinary enum consumers and their independent expected values."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "induction"))
import bench


def source():
    code = [(HERE / "cases.cairo").read_text()]
    for n in (0, 1, 2, 3, 4, 10):
        inputs = list(range(20, 20+n))
        outputs = (inputs[:3] + [11, 12, 13][n:]) + [max(n-3, 0)]
        code.append(f"""#[test]
fn parse_{n}() {{
    assert!(parse3(array!{inputs}.span()) == {tuple(outputs)});
}}""")
    return "\n".join(code)+"\n"


bench.source = source
if __name__ == "__main__":
    bench.main()
