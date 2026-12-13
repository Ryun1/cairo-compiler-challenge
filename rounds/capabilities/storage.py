"""Count runtime builtin use on the same ERC20 library dispatcher."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from admission import HERE, WORK, ENV, TREES, digest, host, revision
from measure import parse, verify, PROJECT

ERC20 = Path(PROJECT)/"contracts/erc20.cairo"
CONFIG = '[crate_roots]\nprobe = "src"\n[config.global]\nedition = "2024_07"\n'
TOOLS = {k:t/"target/release/cairo-test" for k,t in TREES.items()}


def review(data):
    assert data["probe"]==digest(HERE/"probe.cairo") and data["runner"]==digest(Path(__file__))
    assert data["config"]==CONFIG and not verify(data)
    rows=data["samples"][0]["vm"]
    assert len(rows)==4
    for name,hashes,reads,writes in (("scalar",0,1,0),("balance",1,2,0),
                                      ("allowance",2,2,0),("zero_transfer",2,4,4)):
        row=rows["probe::tests::"+name]
        assert row["syscall.LibraryCall"]==1
        assert row.get("builtin.pedersen_builtin",0)==hashes
        assert row["syscall.StorageRead"]==reads and row.get("syscall.StorageWrite",0)==writes
        print(name,hashes,reads,writes)


def main(out):
    def pins():
        return {k:dict(**revision(t),binary=digest(TOOLS[k])) for k,t in TREES.items()}
    assert digest(TREES["A"]/ERC20)==digest(TREES["B"]/ERC20)
    data=dict(revisions=pins(),machine=host(),config=CONFIG,contract=digest(TREES["A"]/ERC20),
              probe=digest(HERE/"probe.cairo"),runner=digest(Path(__file__)),samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root=Path(tmp)
        (root/"src").mkdir()
        (root/"cairo_project.toml").write_text(CONFIG)
        (root/"src/lib.cairo").write_bytes((TREES["A"]/ERC20).read_bytes()+(HERE/"probe.cairo").read_bytes())
        for arm in "ABBA":
            text=subprocess.check_output([TOOLS[arm],"--starknet","--print-resource-usage",root],
                                         cwd=TREES[arm],text=True,env=ENV,timeout=120)
            data["samples"].append(dict(arm=arm,vm=parse(text,4)))
    assert data["revisions"]==pins()
    review(data)
    with out.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__=="__main__":
    main(Path(sys.argv[1]))
