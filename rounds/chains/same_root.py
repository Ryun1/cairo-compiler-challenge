"""Cross-run release test binaries using the same checkout for corelib discovery."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
from measure import WORK, ENV, digest

if __name__ == "__main__":
    data = json.loads((HERE/"core.json").read_text())
    rows = []
    for name, arm in (("radix","B"),("divapps","A")):
        root = WORK/name
        source = WORK/("divapps" if arm=="B" else "radix")/"target/release/cairo-test"
        assert digest(source) == data["revisions"][arm]["binary"]
        with tempfile.TemporaryDirectory(dir=root/"target") as tmp:
            exe = Path(tmp)/"cairo-test"
            shutil.copy2(source,exe)
            output = subprocess.check_output([exe, "--print-resource-usage", "-f",
                                              "test_sha256_byte_array", "corelib"],
                                             cwd=root,env=ENV,text=True,timeout=360)
            assert "1 passed; 0 failed;" in output
            print(name,arm,output[-520:],flush=True)
            rows.append(dict(root=name,arm=arm,output=output))
    with Path(sys.argv[1]).open("x") as f:
        json.dump(rows,f,indent=2)
        f.write("\n")
