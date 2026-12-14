// Run the Falcon round's cairo-test vectors over a generated cairo_project.toml.
// Usage: falcon PROJECT [FILTER]. The project file sets per-crate cfg, editions and deps.
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::cfg::{Cfg, CfgSet};
use cairo_lang_lowering::optimizations::config::Optimizations;
use cairo_lang_lowering::utils::InliningStrategy;
use cairo_lang_test_plugin::{TestsCompilationConfig, compile_test_prepared_db, test_plugin_suite};
use cairo_lang_test_runner::{CompiledTestRunner, TestRunConfig};
use std::path::Path;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let mut builder = RootDatabase::builder();
    builder
        .detect_corelib()
        .with_optimizations(Optimizations::enabled_with_default_movable_functions(
            InliningStrategy::Default,
        ))
        .with_cfg(CfgSet::from_iter([Cfg::name("test"), Cfg::kv("target", "test")]))
        .with_default_plugin_suite(test_plugin_suite());
    let mut db = builder.build().unwrap();
    let inputs = setup_project(&mut db, Path::new(&args[1])).unwrap();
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
        filter: args.get(2).cloned().unwrap_or_default(),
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
