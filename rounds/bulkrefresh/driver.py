"""Compile an unchanged caller against the cairo-test-derived release libraries."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"regions/contracts"))
from link import cycle,link

SCRATCH=cycle.WORK/"bulkrefreshrun"


def src(mode):
    s=(cycle.HERE/"client.rs").read_text()
    if mode!="errors":
        s=s.replace('env!("CARGO_MANIFEST_DIR")','&std::env::var("CARGO_MANIFEST_DIR").unwrap()')
    if mode=="errors":
        s=s.split("fn main()")[0].replace("use std::time::Instant;","")+(HERE.parent/"recompile/diagnostics.rs").read_text()
        s=s.replace("use cairo_lang_filesystem::db::set_file_override;",
                    "use cairo_lang_filesystem::db::update_file_overrides_input_helper;")
        s=s.replace("set_file_override(&mut db, file.clone(), text);",
                    "let next=update_file_overrides_input_helper(&db,file.clone(),text);\n"
                    "            group.set_file_overrides(&mut db).to(Some(next));")
    if mode!="managed":
        s="use salsa::Setter;\n"+s.replace("group.refresh_file_overrides(&mut db, state);",
            "group.set_file_overrides(&mut db).to(Some(state));").replace(
            "group.refresh_file_overrides(&mut db, state.clone());",
            "group.set_file_overrides(&mut db).to(Some(state.clone()));")
        assert "refresh_file_overrides" not in s
    return s


def build(name,mode):
    tree=cycle.WORK/name
    root=SCRATCH/mode if mode=="errors" else SCRATCH/"aligned"/mode
    root.mkdir(exist_ok=True)
    text=src(mode)
    with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
        f=Path(tmp)/"program.rs"
        f.write_text(text)
        deps=link(tree, root/name, driver=f)
    record=dict(machine=cycle.host(),revision=cycle.revision(tree),libraries=deps,
        cli=cycle.digest(tree/"target/release/cairo-test"),binary=cycle.digest(root/name),
        source=hashlib.sha256(text.encode()).hexdigest())
    with (root/(name+".json")).open("x") as out:
        json.dump(record,out,sort_keys=True,indent=2)
    return record


if __name__=="__main__":
    for name in sys.argv[1:]:
        for mode in (["caller","errors"] if name=="base" else ["caller","errors","managed"]):
            if name in ("base","zenith") and mode=="errors" and (SCRATCH/mode/(name+".json")).exists():
                continue
            print(name,mode,build(name,mode)["binary"],flush=True)
