// Exercise ordinary, no-gas and explicitly unmetered identity copies.
// The optimized compiler uses its ordinary strategy unless the caller opts in.
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::cfg::{Cfg, CfgSet};
use cairo_lang_lowering::optimizations::OptimizationTarget;
use cairo_lang_lowering::optimizations::config::{LoopMetering, Optimizations};
use cairo_lang_lowering::utils::InliningStrategy;
use cairo_lang_starknet::starknet_plugin_suite;
use cairo_lang_test_plugin::{TestsCompilationConfig, compile_test_prepared_db, test_plugin_suite};
use cairo_lang_test_runner::{CompiledTestRunner, TestRunConfig};
use std::path::Path;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let strategy = InliningStrategy::Default;
    let mut flags = vec![Cfg::name("test"), Cfg::kv("target", "test")];
    let path = Path::new(&args[2]);
    let starknet = args.get(3).is_some_and(|arg| arg == "--starknet");
    let mode = args[1].as_str();
    assert!(matches!(
        mode,
        "default" | "off" | "on" | "rollback" | "ungassed" | "pair" | "quad"
    ));
    let gas = mode != "ungassed";
    let mut builder = RootDatabase::builder();
    if !gas {
        flags.push(Cfg::kv("gas", "disabled"));
        builder.skip_auto_withdraw_gas();
    }
    let options = Optimizations::enabled_with_default_movable_functions(strategy)
        .with_loop_metering(match mode {
            "pair" => LoopMetering::Pair,
            "quad" => LoopMetering::Quad,
            _ => LoopMetering::Single,
        });
    #[cfg(candidate)]
    let options = if mode == "default" {
        options
    } else {
        options.with_unmetered_identity_copy_elision(matches!(mode, "on" | "rollback"))
    };
    builder
        .detect_corelib()
        .with_optimizations(options)
        .with_cfg(CfgSet::from_iter(flags))
        .with_default_plugin_suite(test_plugin_suite());
    if starknet {
        builder.with_default_plugin_suite(starknet_plugin_suite());
    }
    let mut db = builder.build().unwrap();
    if mode == "rollback" {
        OptimizationTarget::from_allowed(|id| id != "struct_deconstruct").install(&mut db);
    }
    let inputs = setup_project(&mut db, path).unwrap();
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
    let config = TestRunConfig {
        filter: args.get(4).cloned().unwrap_or_default(),
        include_ignored: false,
        ignored: false,
        profiler_config: None,
        gas_enabled: gas,
        print_resource_usage: true,
    };
    CompiledTestRunner::new(compiled, config)
        .run(Some(&db))
        .unwrap();
}
