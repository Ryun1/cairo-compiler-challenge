"""Materialize the pinned OpenZeppelin module without editing it."""
from contextlib import contextmanager
from pathlib import Path
import tempfile
from fixtures import HERE,WORK,math,K,R,N,M

CASES=(
    ("empty",0,0,0,0,False),
    ("single",1,10**18,10**18+1,9*10**17,False),
    ("dust",64,1,10**18,7*10**18,True),
    ("ordinary",64,10**20+3,10**25+5,9*10**24+3,False),
    ("batch",256,10**23+1,11*10**26,10**27,False),
    ("large",64,R*R//1024,R+5,R+2,True),
    ("cross",64,10**20,M-2,M-3,False),
    ("maximum",1,M-7,M,M,False),
)


def expected():
    rows=[]
    for name,count,seed,supply,reserves,up in CASES:
        shares=7
        for i in range(count):
            q,r=divmod((seed+i)*supply,reserves)
            assert seed+i<N and q<N
            shares+=q+int(up and r>0)
        assert shares<N
        rows.append(f"""
    #[test]
    fn {name}() {{
        run({count}, {seed}, {supply}, {reserves}, {str(up).lower()}, {shares});
    }}
""")
    return "".join(rows)+"}\n"


def check():
    source=(HERE/"vault/lib.cairo").read_text()
    assert source.endswith(expected()) and source.count("#[test]")==len(CASES)


@contextmanager
def project():
    check()
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        dest=Path(tmp)/"vault"
        dest.mkdir()
        for name in ("lib.cairo","cairo_project.toml"):
            (dest/name).write_bytes((HERE/"vault"/name).read_bytes())
        (dest/"math.cairo").write_text(math())
        yield dest


if __name__=="__main__":
    print(expected(),end="")
