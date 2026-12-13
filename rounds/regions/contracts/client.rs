//! Fresh compiler process. A separate instrumented executable compares every size query.
use std::path::Path;
use std::time::Instant;

use cairo_lang_compiler::CompilerConfig;
use cairo_lang_compiler::compile_prepared_db_program;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_sierra::program::Program;
use cairo_lang_sierra_generator::canonical_id_replacer::CanonicalReplacer;
use cairo_lang_sierra_generator::replace_ids::SierraIdReplacer;
use cairo_lang_test_plugin::TestsCompilationConfig;
use cairo_lang_test_runner::TestCompiler;

mod common;
#[cfg(meter)]
mod estimates;

fn app(path: &Path) -> Program {
    let config = TestsCompilationConfig {
        starknet: true,
        add_statements_functions: false,
        add_statements_code_locations: false,
        contract_declarations: None,
        contract_crate_ids: None,
        executable_crate_ids: None,
        add_functions_debug_info: false,
        add_type_names: false,
        replace_ids: false,
    };
    #[allow(unused_mut)]
    let mut compiler = TestCompiler::try_new(path, false, true, config).unwrap();
    #[cfg(meter)]
    estimates::install(&mut compiler.db);
    let compiled = compiler.build().unwrap();
    assert_eq!(compiled.metadata.named_tests.len(), 87);
    compiled.sierra_program.program
}

fn stake(path: &Path) -> Program {
    // Same entry crate and flags as tests/benches/common/mod.rs::run_cairo_to_sierra.
    let config = common::BenchConfig {
        name: "staking",
        path: path.to_owned(),
        starknet: true,
        sierra_phases: false,
        main_crate: Some("staking"),
    };
    let mut db = common::build_db(&config, false);
    #[cfg(meter)]
    estimates::install(&mut db);
    let mut inputs = setup_project(&mut db, path).unwrap();
    inputs.retain(|i| matches!(i, CrateInput::Real { name, .. } if name == "staking"));
    assert_eq!(inputs.len(), 1);
    let diagnostics_reporter = DiagnosticsReporter::ignoring()
        .with_crates(&inputs)
        .allow_warnings();
    let ids = CrateInput::into_crate_ids(&db, inputs);
    compile_prepared_db_program(
        &db,
        ids,
        CompilerConfig {
            diagnostics_reporter,
            ..Default::default()
        },
    )
    .unwrap()
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let path = Path::new(&args[2]);
    let out = Path::new(&args[3]);
    let start = Instant::now();
    let program = match args[1].as_str() {
        "app" => app(path),
        "stake" => stake(path),
        _ => panic!(),
    };
    let elapsed = start.elapsed().as_nanos();
    eprintln!(
        "result {elapsed} {} {}",
        program.funcs.len(),
        program.statements.len()
    );
    std::fs::write(out.join("original.sierra"), format!("{program}\n")).unwrap();
    let canonical = CanonicalReplacer::from_program(&program).apply(&program);
    std::fs::write(out.join("program.sierra"), format!("{canonical}\n")).unwrap();
}
