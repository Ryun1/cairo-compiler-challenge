"""Compare source, named Sierra and emitted CASM on every supported mode."""
import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from measure_pairs import AFTER, BEFORE, HERE, ENV, invoke, pins, measure

MODES={"before":(BEFORE,"single"),"default":(AFTER,"single"),
       "restricted":(AFTER,"restricted"),"after":(AFTER,"eight")}
FILES=("single","custom","equal")


def generate(write=False,home=HERE,after=AFTER):
    compiler=AFTER/"target/release/sierra-compile"
    data=dict(pins=pins(after),assembler=measure.digest(compiler),classes={},programs={},
              sources={tag:measure.digest(HERE/(tag+".cairo")) for tag in (*FILES,"contract")})
    with tempfile.TemporaryDirectory() as scratch:
        raw=Path(scratch)/"raw.sierra"
        casm=Path(scratch)/"program.casm"
        for arm,(tree,mode) in MODES.items():
            if tree==AFTER:
                tree=after
            data["classes"][arm]=json.loads(invoke(tree,mode,"class",HERE/"contract.cairo"))
            for tag in FILES:
                entry=HERE/(tag+".cairo")
                named=invoke(tree,mode,"named",entry).encode()
                raw.write_text(invoke(tree,mode,"raw",entry))
                subprocess.run([compiler,raw,casm],env=dict(ENV,PRINT_CASM_BYTECODE_OFFSETS="1"),check=True)
                end=re.fullmatch(r"ret; // (\d+)",casm.read_text().splitlines()[-1])
                assert end
                row=dict(raw=measure.digest(raw),sierra=hashlib.sha256(named).hexdigest(),
                         casm=measure.digest(casm),words=int(end[1])+1)
                data["programs"].setdefault(tag,{})[arm]=row
                print(tag,arm,row["words"],flush=True)
                if tag=="single" and arm in ("before","after"):
                    for suffix,text in (("sierra",named),("casm",casm.read_bytes())):
                        record=home/f"{tag}_{arm}.{suffix}"
                        if write:
                            with record.open("xb") as out:
                                out.write(text)
                        else:
                            assert record.read_bytes()==text
    assert data["pins"]==pins(after)
    validate(data,home)
    return data


def validate(data,home=HERE):
    for tag,digest in data["sources"].items():
        assert digest==measure.digest(HERE/(tag+".cairo"))
    for tag in FILES:
        # Internal numeric IDs shift with declarations. Compare the
        # name-resolved program, exact CASM, and class artifacts instead.
        original=data["programs"][tag]
        assert original["default"]==original["restricted"]
        row={k:{c:v for c,v in arm.items() if c!="raw"} for k,arm in original.items()}
        assert row["before"]==row["default"]==row["restricted"]
        if tag=="custom":
            assert row["before"]==row["after"]
        else:
            assert row["before"]!=row["after"]
    for arm in ("before","after"):
        for suffix in ("casm","sierra"):
            assert measure.digest(home/f"single_{arm}.{suffix}")==data["programs"]["single"][arm][suffix]
    classes=data["classes"]
    assert classes["before"]==classes["default"]==classes["restricted"]
    a,b=(classes[k] for k in ("before","after"))
    assert a["abi"]==b["abi"]
    assert {item:[x["selector"] for x in v] for item,v in a["entries"].items()}=={
            item:[x["selector"] for x in v] for item,v in b["entries"].items()}
    assert (a["sierra"],b["sierra"],a["casm"],b["casm"])==((454,687,849,1226) if home==HERE else (454,735,849,1309))


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    parser=argparse.ArgumentParser()
    parser.add_argument("--record",action="store_true")
    parser.add_argument("--pairs",action="store_true")
    args=parser.parse_args()
    home=HERE/"pairs" if args.pairs else HERE
    after=AFTER.parent/"eq-pairs" if args.pairs else AFTER
    write=args.record
    result=generate(write,home,after)
    pin=home/"sizes.json"
    if write:
        with pin.open("x") as out:
            json.dump(result,out,sort_keys=True,indent=2)
            out.write("\n")
    else:
        assert result==json.loads(pin.read_text())
