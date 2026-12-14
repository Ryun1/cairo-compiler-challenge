"""Check correspondence with the authored mixed-radix Vault benchmark."""
import gzip,hashlib,json,sys
from pathlib import Path
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
VAULT=ROOT/"regions/mixedmul"
sys.path.insert(1,str(ROOT/"releaseproof"))
from snapshot import require
import verify
from locate import render
from verify_dynamic import check_proof

PIN="5cf02da245dc9c4b9291b6d7f0a164190d482cfe04bc466b40e9605eb83b694e"
SELECTOR=0x94e4fcbbb52184978683d4364d66cbc2953decfc5350c143ce1e932e65f52b

def selected():
    blob=(VAULT/"vault.json.gz").read_bytes()
    require(hashlib.sha256(blob).hexdigest()==PIN,"archive digest")
    data=json.loads(gzip.decompress(blob))
    d=data["result"]
    receipt=json.loads((VAULT/"vault.json").read_text())
    same=receipt["trials"][1]["samples"][1]["contract"]
    require(d["hash"]==same["compiled_hash"] and data["version"]["commit"]==receipt["revisions"]["B"]["commit"],"class drift")
    a=d["class"]
    for e in a["entry_points_by_type"]["EXTERNAL"]:
        if int(e["selector"],16)==SELECTOR:
            require(e["offset"]==161,"selector")
            break
    else:
        raise ValueError("external selector")
    words=[int(v,16) for v in a["bytecode"]]
    require(d["functions"][20][2]==1939 and a["bytecode_segment_lengths"][20]==128,"body")
    return SimpleNamespace(record=d,segments={1939:words[1939:2067]},contains=lambda pc:1939<=pc<2067)
