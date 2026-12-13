"""Link the class harness against the exact release artifacts of starknet-compile."""
import json
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]/"workspace"
TREE = WORK/"targets"


def build():
    original = (HERE.parent/"flow/classes.rs").read_text()
    start = original.index("    let mut db = RootDatabase")
    end = original.index("    let extracted = class.")
    harness = original[:start]+"""
    use cairo_lang_starknet::compile::size::{ClassSize,compile_for_size};
    let mut builder = RootDatabase::builder();
    builder.detect_corelib()
        .with_optimizations(Optimizations::enabled_with_default_movable_functions(InliningStrategy::Default))
        .with_cfg(CfgSet::from_iter(flags))
        .with_default_plugin_suite(starknet_plugin_suite());
    let path = Path::new(&args[2]);
    let config = CompilerConfig {
        diagnostics_reporter: DiagnosticsReporter::stderr(),
        ..Default::default()
    };
    let start = std::time::Instant::now();
    let class = match args[3].as_str() {
        "compact" => compile_for_size(&mut builder,path,None,config,Default::default(),ClassSize::UNBOUNDED).unwrap(),
        "default" => {
            let mut db = builder.build().unwrap();
            let inputs = setup_project(&mut db,path).unwrap();
            let mut config = config;
            config.diagnostics_reporter = config.diagnostics_reporter.with_crates(&inputs);
            let ids = CrateInput::into_crate_ids(&db,inputs);
            compile_contract_in_prepared_db(&db,None,ids,config).unwrap()
        }
        _ => panic!("Unknown policy"),
    };
    let elapsed = start.elapsed().as_nanos() as u64;
    let sierra = class.sierra_program.clone();
""" + original[end:]
    harness = harness.replace('"abi": abi,','"ns":elapsed,"program":sierra,"abi": abi,')
    messages = subprocess.check_output(["cargo","build","--locked","--release","-p","starknet-compile",
        "--message-format=json-render-diagnostics"],text=True,cwd=TREE)
    cmd = ["rustc","--edition=2024","-O","-C","overflow-checks=yes","-L","dependency="+str(TREE/"target/release/deps")]
    for record in map(json.loads,messages.splitlines()):
        if record.get("reason")!="compiler-artifact" or record["profile"]["opt_level"]!="3":
            continue
        name = record["target"]["name"]
        if name.startswith("cairo_lang_") or name=="serde_json":
            for lib in record["filenames"]:
                if lib.endswith(".rlib"):
                    cmd.extend(["--extern",name+"="+lib])
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        file = Path(tmp)/"target_harness.rs"
        file.write_text(harness)
        subprocess.run([*cmd,file,"-o",WORK/"targets-classes"],cwd=TREE,check=True)


if __name__=="__main__":
    build()
