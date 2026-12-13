use cairo_lang_compiler::CompilerConfig;
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::cfg::{Cfg, CfgSet};
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_lowering::optimizations::config::Optimizations;
use cairo_lang_lowering::utils::InliningStrategy;
use cairo_lang_starknet::compile::compile_contract_in_prepared_db;
use cairo_lang_starknet::starknet_plugin_suite;
use cairo_lang_starknet_classes::casm_contract_class::CasmContractClass;
use std::path::Path;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let mut flags = vec![Cfg::kv("target", "starknet-contract")];
    if args[1] == "counter" {
        flags.push(Cfg::kv("feature", "starknet"));
    } else if args[1] == "counter_blake3" {
        flags.push(Cfg::kv("feature", "blake3"));
    } else if args[1] == "blake2s" || args[1] == "counter_blake2s" {
        flags.push(Cfg::kv("feature", "blake2s"));
    }
    let mut db = RootDatabase::builder()
        .detect_corelib()
        .with_optimizations(Optimizations::enabled_with_default_movable_functions(
            InliningStrategy::Default,
        ))
        .with_cfg(CfgSet::from_iter(flags))
        .with_default_plugin_suite(starknet_plugin_suite())
        .build()
        .unwrap();
    let inputs = setup_project(&mut db, Path::new(&args[2])).unwrap();
    let config = CompilerConfig {
        diagnostics_reporter: DiagnosticsReporter::stderr().with_crates(&inputs),
        ..Default::default()
    };
    let ids = CrateInput::into_crate_ids(&db, inputs);
    let class = compile_contract_in_prepared_db(&db, None, ids, config).unwrap();
    let extracted = class.extract_sierra_program(false).unwrap();
    let compatibility = extracted
        .validate_version_compatible(Default::default())
        .err();
    let abi = class.abi.as_ref().unwrap().clone();
    let selectors = class.entry_points_by_type.clone();
    let words = class.sierra_program.len();
    let casm = CasmContractClass::from_contract_class(class, extracted, false, usize::MAX).unwrap();
    let result = serde_json::json!({
        "abi": abi, "entries": selectors, "sierra": words, "bytecode": casm.bytecode.len(),
        "compiled_hash": format!("{:#x}", casm.compiled_class_hash()),
        "unsupported": compatibility.map(|e| e.to_string()),
    });
    println!("{result}");
}
