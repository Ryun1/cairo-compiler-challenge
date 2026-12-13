//! Standalone compiler consumer. Batch only on an explicit request and
//! when the target supplies the immutable multi-pop and deconstruction.
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_compiler::{CompilerConfig, compile_prepared_db_program};
use cairo_lang_filesystem::cfg::{Cfg, CfgSet};
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_lowering::optimizations::OptimizationTarget;
use cairo_lang_starknet::compile::compile_contract_in_prepared_db;
use cairo_lang_starknet::starknet_plugin_suite;
use cairo_lang_starknet_classes::casm_contract_class::CasmContractClass;
use cairo_lang_test_plugin::{TestsCompilationConfig, compile_test_prepared_db, test_plugin_suite};
use cairo_lang_test_runner::{CompiledTestRunner, TestRunConfig};
use std::path::Path;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let policy = &args[1];
    let mode = args[2].as_str();
    let path = Path::new(&args[3]);
    let test = matches!(mode, "test" | "starknet");
    let contract = mode == "class";
    let starknet = mode == "starknet" || contract;
    let mut builder = RootDatabase::builder();
    let mut flags = Vec::new();
    let target = match policy.as_str() {
        "single" | "eight" => OptimizationTarget::SIERRA,
        "restricted" => {
            OptimizationTarget::from_allowed(|id| id != "array_snapshot_multi_pop_front")
        }
        _ => panic!("invalid policy"),
    };
    if policy != "single" && target.multi_pop {
        flags.push(Cfg::kv("scalar_span_eq", "batch8"));
    }
    if test {
        flags.extend([Cfg::name("test"), Cfg::kv("target", "test")]);
        builder.with_default_plugin_suite(test_plugin_suite());
    } else if contract {
        flags.push(Cfg::kv("target", "starknet-contract"));
    }
    if starknet {
        builder.with_default_plugin_suite(starknet_plugin_suite());
    }
    let mut db = builder
        .detect_corelib()
        .with_cfg(CfgSet::from_iter(flags))
        .build()
        .unwrap();
    target.install(&mut db);
    let inputs = setup_project(&mut db, path).unwrap();
    if test {
        let compiled = compile_test_prepared_db(
            &db,
            TestsCompilationConfig {
                starknet,
                contract_declarations: None,
                contract_crate_ids: None,
                executable_crate_ids: None,
                add_statements_functions: false,
                add_statements_code_locations: false,
                add_functions_debug_info: false,
                add_type_names: false,
                replace_ids: false,
            },
            inputs.clone(),
            DiagnosticsReporter::stderr().with_crates(&inputs),
        )
        .unwrap();
        println!(
            "statements {}",
            compiled.sierra_program.program.statements.len()
        );
        CompiledTestRunner::new(
            compiled,
            TestRunConfig {
                filter: args.get(4).cloned().unwrap_or_default(),
                include_ignored: false,
                ignored: false,
                profiler_config: None,
                gas_enabled: true,
                print_resource_usage: true,
            },
        )
        .run(Some(&db))
        .unwrap();
        return;
    }
    let config = CompilerConfig {
        diagnostics_reporter: DiagnosticsReporter::stderr().with_crates(&inputs),
        replace_ids: mode == "named",
        ..Default::default()
    };
    let ids = CrateInput::into_crate_ids(&db, inputs);
    if contract {
        let class = compile_contract_in_prepared_db(&db, None, ids, config).unwrap();
        let program = class.extract_sierra_program(false).unwrap();
        let abi = class.abi.clone();
        let selectors = class.entry_points_by_type.clone();
        let words = class.sierra_program.len();
        let casm =
            CasmContractClass::from_contract_class(class, program, false, usize::MAX).unwrap();
        println!(
            "{}",
            serde_json::json!({
                "abi":abi,"entries":selectors,"sierra":words,"casm":casm.bytecode.len(),
                "compiled_hash":format!("{:#x}",casm.compiled_class_hash()),
            })
        );
    } else {
        assert!(matches!(mode, "named" | "raw"));
        print!("{}", compile_prepared_db_program(&db, ids, config).unwrap());
    }
}
