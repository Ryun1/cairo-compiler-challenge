"""Reconstruct inherited CASM snapshots using the unmodified baseline compiler."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
A, B = [ROOT/"workspace"/t for t in ("partition","capabilities")]
DATA = Path("crates/cairo-lang-starknet/test_data")


def main(write=False):
    if subprocess.check_output(["git","rev-parse","HEAD"],cwd=A,text=True).strip() != "e6c426dc51cb7c839504e2e4d61fe9b129c74861":
        raise ValueError("Unexpected baseline")
    source = (A/"crates/cairo-lang-starknet-classes/src/casm_contract_class_test.rs").read_text()
    block = source.split("fn test_casm_contract_from_contract_class_from_contracts_crate(")[0].split("/// <test_case>.compiled_contract_class.json.")[-1]
    names = re.findall(r'#\[test_case\("([^"]+)"\)\]',block)
    assert len(names)==17
    changes = {}
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)/"class.json"
        for name in names:
            src = DATA/(name+".contract_class.json")
            dst = DATA/(name+".compiled_contract_class.json")
            assert (A/src).read_bytes()==(B/src).read_bytes()
            subprocess.run([A/"target/release/starknet-sierra-compile","--add-pythonic-hints",
                            "--allowed-libfuncs-list-name","all",A/src,out],check=True,cwd=A)
            data = out.read_bytes() + b"\n"
            if data != (A/dst).read_bytes():
                changes[dst] = data
            if not write:
                assert (B/dst).read_bytes()==data
    assert len(changes)==7
    for dst,data in changes.items():
        print(dst.name,len(data))
        if write:
            assert (B/dst).read_bytes()==(A/dst).read_bytes()
            (B/dst).write_bytes(data)


if __name__ == "__main__":
    main(sys.argv[1:]==["--write"])
