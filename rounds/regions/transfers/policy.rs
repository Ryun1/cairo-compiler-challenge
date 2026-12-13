// Run fixtures at the public optimization settings beyond the default.
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::cfg::{Cfg, CfgSet};
use cairo_lang_lowering::optimizations::config::{LoopMetering, Optimizations};
use cairo_lang_lowering::utils::InliningStrategy;
use cairo_lang_test_plugin::{TestsCompilationConfig, compile_test_prepared_db, test_plugin_suite};
use cairo_lang_test_runner::{CompiledTestRunner, TestRunConfig};
use std::path::Path;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let options = Optimizations::enabled_with_default_movable_functions(InliningStrategy::Default);
    let policy = match args[1].as_str() {
        "disabled" => Optimizations::Disabled,
        "skip" => {
            let Optimizations::Enabled(opts) = options else {
                unreachable!()
            };
            Optimizations::Enabled(opts.with_skip_const_folding(true))
        }
        "pair" => options.with_loop_metering(LoopMetering::Pair),
        "quad" => options.with_loop_metering(LoopMetering::Quad),
        _ => panic!("Invalid policy"),
    };
    let flags = vec![
        Cfg::name("test"),
        Cfg::kv("target", "test"),
        Cfg::kv("feature", "reference_vectors"),
    ];
    let path = Path::new(&args[2]);
    let mut builder = RootDatabase::builder();
    builder
        .detect_corelib()
        .with_optimizations(policy)
        .with_cfg(CfgSet::from_iter(flags))
        .with_default_plugin_suite(test_plugin_suite());
    let mut db = builder.build().unwrap();
    let inputs = setup_project(&mut db, path).unwrap();
    let compiled = compile_test_prepared_db(
        &db,
        TestsCompilationConfig {
            starknet: false,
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
        filter: String::new(),
        include_ignored: false,
        ignored: false,
        profiler_config: None,
        gas_enabled: true,
        print_resource_usage: true,
    };
    CompiledTestRunner::new(compiled, config)
        .run(Some(&db))
        .unwrap();
}
