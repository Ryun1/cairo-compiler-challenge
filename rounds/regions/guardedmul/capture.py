"""Independent emitted class and reference export using the original release libraries."""
import gzip
from pathlib import Path
import json
import subprocess
import sys
import tempfile

import apps
from apps import HERE,WORK,vault
sys.path.insert(0,str(HERE.parent/"linerates"))
import windows
from windows import cycle,link,digest,pack


def driver():
    text=windows.driver("vault","vault::vault","allocate")
    start=text.index('        if lib.generic_id.0.as_str() != "bounded_int_div_rem"')
    end=text.index('    }\n    // Keep the entire class',start)
    return text[:start]+(HERE/"refs.rs").read_text()+text[end:]


def sources():
    return dict(runner=cycle.digest(HERE/"capture.py"),export=cycle.digest(HERE/"refs.rs"),
                dependencies=windows.sources())


def capture(tree,path):
    def pins():
        return dict(version=cycle.revision(tree),sources=sources(),machine=cycle.host(),
                    bench=cycle.digest(tree/"tests/benches/common/mod.rs"))
    meta=pins()
    with tempfile.TemporaryDirectory(dir=WORK) as tmp,vault.project() as project:
        source=Path(tmp)/"site.rs"
        source.write_text(driver())
        exe=Path(tmp)/"site"
        libs=link(tree,exe,driver=source,extra=("cairo_lang_casm","cairo_lang_runner"))
        executable=cycle.digest(exe)
        def collect():
            return json.loads(subprocess.check_output([exe,project],cwd=tree,env=cycle.ENV,
                                                       timeout=480))
        result=collect()
        print(result["name"],result["hash"],len(result["rows"]),flush=True)
        assert result==collect() and pins()==meta and executable==cycle.digest(exe)
    record=dict(**meta,driver=executable,libs=libs,result=result,repeats=[digest(result)]*2)
    with path.open("xb") as out:
        out.write(gzip.compress(pack(record),mtime=0))


if __name__=="__main__":
    capture(WORK/"guardedmul",Path(sys.argv[1]))
