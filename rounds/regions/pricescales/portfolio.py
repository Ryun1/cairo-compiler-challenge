"""Generate ordinary and limit price checks in unbounded integers."""
from fixtures import HERE,R,M
W=10**18
D=10**27
CASES=(
    ("empty",0,0,0,0,0),
    ("one",1,W,3*W//2,D,2*W//100),
    ("tiny",64,1,W//3,D+2,1),
    ("regular",64,1000*W,101*W+1,12*D//10,5*W//100),
    ("large",256,10**27,93*W+3,D+D//8,W//10),
    ("high_limb",64,M-64,W,D,W//4),
    ("reserves",64,2**119,3*W,2*D,W),
)


def expected():
    rows=[]
    for name,count,seed,price,index,haircut in CASES:
        balance=5*R
        for i in range(count):
            gross=(seed+i)*price//W
            adjusted=gross*index//D
            reserve=adjusted*haircut//W
            assert seed+i<R and gross<R and 0<=reserve<=adjusted<R
            balance+=adjusted-reserve
        high,low=divmod(balance,R)
        rows.append(f"""
    #[test]
    fn {name}() {{
        run({count}, {seed}, {price}, {index}, {haircut}, u256 {{ low: {low}, high: {high} }});
    }}
""")
    return "".join(rows)+"}\n"


def check():
    source=(HERE/"portfolio/lib.cairo").read_text()
    assert source.endswith(expected()) and source.count("#[test]")==len(CASES)


if __name__=="__main__":
    print(expected(),end="")
