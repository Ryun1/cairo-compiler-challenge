"""Link only existing release rlibs without invoking Cargo during other campaigns."""
from pathlib import Path
import json
import sys
import subprocess
import tempfile

from measure import WORK, HERE, ENV


def link(name, source="staking"):
    tree = WORK/name
    deps = tree/"target/release/deps"
    cmd = ["rustc","--edition=2024","-O","-C","overflow-checks=yes",
           "-L","dependency="+str(deps)]
    meta = deps.parent/".fingerprint"
    compiler, = meta.glob("cairo-lang-compiler-*/lib-cairo_lang_compiler.json")
    profile = json.loads(compiler.read_text())["profile"]
    imports = {}
    for pattern in ["libcairo_lang_*.rlib","libsalsa-*.rlib","libserde_json-*.rlib"]:
        for path in deps.glob(pattern):
            key = path.name[3:].split("-")[0]
            suffix = path.stem.split("-")[-1]
            file = meta/(key.replace("_","-")+"-"+suffix)/("lib-"+key+".json")
            if not file.exists() or json.loads(file.read_text())["profile"]!=profile:
                continue
            if key in imports:
                raise ValueError("Ambiguous rlib: "+key)
            imports[key] = path
            cmd.extend(["--extern",key+"="+str(path)])
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        path = Path(tmp)/"driver.rs"
        path.write_text((HERE/(source+".rs")).read_text().replace("mod common;",
                        f'#[path="{tree}/tests/benches/common/mod.rs"] mod common;'))
        subprocess.run([*cmd,path,"-o",WORK/(name+"-"+source)],cwd=tree,check=True,
                       env=dict(ENV,CARGO_MANIFEST_DIR=str(tree/"tests")))


if __name__=="__main__":
    link(*sys.argv[1:])
