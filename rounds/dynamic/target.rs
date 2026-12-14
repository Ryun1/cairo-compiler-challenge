//! Exercise individual capabilities of the dynamic projection backend.
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_compiler::{CompilerConfig, compile_prepared_db_program};
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_lowering::optimizations::OptimizationTarget;
use std::path::Path;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert!(matches!(
        args[1].as_str(),
        "full"
            | "array_snapshot_pop_front"
            | "u32_eq"
            | "u32_to_felt252"
            | "felt252_sub"
            | "felt252_is_zero"
    ));
    let mut db = RootDatabase::builder().detect_corelib().build().unwrap();
    let target = OptimizationTarget::from_allowed(|id| id != args[1]);
    target.install(&mut db);
    let inputs = setup_project(&mut db, Path::new(&args[2])).unwrap();
    let config = CompilerConfig {
        diagnostics_reporter: DiagnosticsReporter::stderr().with_crates(&inputs),
        replace_ids: true,
        ..Default::default()
    };
    let ids = CrateInput::into_crate_ids(&db, inputs);
    print!("{}", compile_prepared_db_program(&db, ids, config).unwrap());
}
