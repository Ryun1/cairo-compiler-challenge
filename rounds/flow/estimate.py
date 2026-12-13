"""Instrument a copy of the pinned estimator via the public lowering callback."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import link
from measure import HERE, WORK, PROJECT, ENV, digest, host, revision


def instrument(tree):
    db = (tree/"crates/cairo-lang-compiler/src/db.rs").read_text()
    estimator = db[db.index("fn estimate_code_size("):db.index("#[salsa::db]")]
    for old,new in [
        ("    let program =", "    let start = std::time::Instant::now();\n    let program ="),
        ("    let builder =", "    let ir = start.elapsed();\n    let builder ="),
        ("    Ok((total_size", '''    eprintln!("sample {} {} {} {}", ir.as_nanos(),
        (start.elapsed()-ir).as_nanos(), n_dummy_functions, total_size);
    Ok((total_size''')]:
        if estimator.count(old) != 1:
            raise ValueError("Unexpected estimator")
        estimator = estimator.replace(old,new)
    return """
use cairo_lang_diagnostics::Maybe;
use cairo_lang_lowering::db::init_lowering_group;
use cairo_lang_lowering::ids::ConcreteFunctionWithBodyId;
use cairo_lang_runnable_utils::builder::RunnableBuilder;
use cairo_lang_sierra_generator::program_generator::get_dummy_program_for_size_estimation;
use salsa::Database;
""" + estimator + (HERE/"program.rs").read_text().replace("    let inputs =", """
    init_lowering_group(&mut db,
        Optimizations::enabled_with_default_movable_functions(InliningStrategy::Default),
        Some(estimate_code_size));
    let inputs =""")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--tree", default="meet")
    args = p.parse_args()
    tree = WORK/args.tree
    pin = revision(tree)
    source = instrument(tree)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        source_file = Path(tmp)/"measure.rs"
        source_file.write_text(source)
        binary = Path(tmp)/"estimate"
        link.link(tree,binary,source_file)
        data = dict(machine=host(), revision=pin, source=digest(source_file),
                    instrument=digest(HERE/"estimate.py"), samples=[])
        for arm in "ABBA":
            cmd = [WORK/(args.tree+"-program") if arm=="A" else binary,PROJECT,"--starknet"]
            result = subprocess.run(cmd,cwd=tree,env=ENV,check=True,capture_output=True)
            h = hashlib.sha256(result.stdout).hexdigest()
            if data.setdefault("sierra",h) != h:
                raise ValueError("Program changed")
            rows = [list(map(int,x.split()[1:])) for x in result.stderr.splitlines()
                    if x.startswith(b"sample ")]
            if bool(rows) != (arm=="B"):
                raise ValueError("Missing samples")
            data["samples"].append(dict(arm=arm, estimates=len(rows),
                sierra_ns=sum(r[0] for r in rows),casm_ns=sum(r[1] for r in rows),
                dummy_functions=sum(r[2] for r in rows),words=sum(r[3] for r in rows)))
    if revision(tree) != pin:
        raise ValueError("Build changed")
    with args.output.open("x") as f:
        json.dump(data,f,indent=2,sort_keys=True)
        f.write("\n")
    print(data["samples"])


if __name__ == "__main__":
    main()
