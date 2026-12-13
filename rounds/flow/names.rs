use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::cfg::{Cfg, CfgSet};
use cairo_lang_lowering::optimizations::config::Optimizations;
use cairo_lang_lowering::utils::InliningStrategy;
use cairo_lang_starknet::starknet_plugin_suite;
use cairo_lang_test_plugin::{TestsCompilationConfig, compile_test_prepared_db, test_plugin_suite};
use std::path::Path;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let strategy = InliningStrategy::Default;
    let path = Path::new(&args[1]);
    let starknet = args.get(2).is_some_and(|arg| arg == "--starknet");
    let mut builder = RootDatabase::builder();
    builder
        .detect_corelib()
        .with_optimizations(Optimizations::enabled_with_default_movable_functions(
            strategy,
        ))
        .with_cfg(CfgSet::from_iter([
            Cfg::name("test"),
            Cfg::kv("target", "test"),
        ]))
        .with_default_plugin_suite(test_plugin_suite());
    if starknet {
        builder.with_default_plugin_suite(starknet_plugin_suite());
    }
    let mut db = builder.build().unwrap();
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
    use cairo_lang_sierra_generator::replace_ids::{DebugReplacer, SierraIdReplacer};
    use std::time::Instant;
    let program = compiled.sierra_program.program;
    let replacer = DebugReplacer { db: &db };
    let reference = replacer.apply(&program);
    let printed = reference.to_string();
    let mut samples = vec![];
    for _ in 0..12 {
        let start = Instant::now();
        let output = std::hint::black_box(replacer.apply(&program));
        samples.push(start.elapsed().as_nanos());
        assert_eq!(output, reference);
        assert_eq!(output.to_string(), printed);
    }
    eprintln!("timings {samples:?}");
    println!("{reference}");
}
