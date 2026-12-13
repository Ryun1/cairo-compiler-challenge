"""Additional compiler allocation boundary for singleton elision."""
import hashlib
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile

from validate import HERE, TREES, common

cli, edits = common.cli, common.edits
cycle = edits.cycle


def driver():
    source = (HERE.parent / "relationindex/traffic.rs").read_text()
    start = source.index("struct Meter;")
    end = source.index("fn run(")
    return """use std::alloc::{GlobalAlloc, Layout, System};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::path::Path;
use cairo_lang_compiler::compile_prepared_db_program;
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::project::setup_single_file_project;
use cairo_lang_filesystem::ids::CrateInput;

""" + source[start:end] + """
fn main() {
    for file in std::env::args().skip(1) {
        let path = Path::new(&file);
        let start = (CALLS.load(Relaxed), BYTES.load(Relaxed));
        let mut db = RootDatabase::builder().detect_corelib().build().unwrap();
        let input = setup_single_file_project(&mut db, path).unwrap();
        let ids = CrateInput::into_crate_ids(&db, vec![input]);
        let p = compile_prepared_db_program(&db, ids, Default::default()).unwrap();
        let calls = CALLS.load(Relaxed) - start.0;
        let bytes = BYTES.load(Relaxed) - start.1;
        println!("{} {calls} {bytes}", path.file_stem().unwrap().to_str().unwrap());
        std::fs::write(path.with_extension("out"), format!("{p}")).unwrap();
    }
}
"""


def metadata():
    return dict(harness=cycle.digest(Path(__file__)), driver=hashlib.sha256(driver().encode()).hexdigest(),
                sources={k:hashlib.sha256(s.encode()).hexdigest() for k,s in cli.sources().items()})


def measure(path):
    trees = {k: cycle.WORK / n for k,n in TREES.items()}
    with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
        folder = Path(tmp)
        client = folder / "whole.rs"
        client.write_text(driver())
        libs = {k:edits.link(t,folder / k,client) for k,t in trees.items()}
        files = {}
        for name,text in cli.sources().items():
            files[name] = folder / (name+".cairo")
            files[name].write_text(text)
        def pins():
            return {k:dict(**cycle.revision(t), cli=cycle.digest(t/"target/release/cairo-test"),
                           driver=cycle.digest(folder/k)) for k,t in trees.items()}
        result = dict(**metadata(), machine=cycle.host(), libs=libs, pins=pins(), samples=[])
        for arm in "ABBA":
            result_text = subprocess.check_output([folder/arm,*files.values()],cwd=trees[arm],
                                                   text=True,env=cycle.ENV,timeout=300)
            row = {}
            for line in result_text.splitlines():
                name,calls,requested = line.split()
                out = files[name].with_suffix(".out")
                assert name not in row
                row[name] = dict(calls=int(calls), requested=int(requested), sierra=cycle.digest(out))
                out.unlink()
            result["samples"].append(dict(arm=arm,values=row))
            print(arm, "captured",flush=True)
        assert result["pins"] == pins()
    with path.open("x") as fp:
        json.dump(result,fp,sort_keys=True,indent=2)
        fp.write("\n")


def verify(path, traffic):
    result = edits.read(path)
    ref = edits.read(traffic)
    assert all(result[k] == v for k,v in metadata().items())
    for key in ("machine","sources","libs"):
        assert result[key] == ref[key]
    for arm in TREES:
        for key in ("commit","tree","cargo_lock","cli"):
            assert result["pins"][arm][key] == ref["pins"][arm][key]
    samples = result["samples"]
    assert "".join(s["arm"] for s in samples) == "ABBA"
    assert all(s["values"].keys() == ref["sources"].keys() for s in samples)
    for name in cli.sources():
        rows = [s["values"][name] for s in samples]
        assert len({r["sierra"] for r in rows}) == 1
        cells = []
        for key in ("calls","requested"):
            a,b,c,d = (r[key] for r in rows)
            assert min(a,b,c,d) > 0
            old,new = median([a,d]),median([b,c])
            cells.append(f"{old:,.0f} → {new:,.0f} ({100*(new/old-1):+.2f}%)")
        print("|",name,"|"," | ".join(cells),"|")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    path = HERE / "whole.json"
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        measure(path)
    verify(path,path.with_name("traffic.json"))
