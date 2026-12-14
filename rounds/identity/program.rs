//! Exercise copy policies through the ordinary Cairo program compiler.
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_compiler::{CompilerConfig, compile_prepared_db_program};
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_lowering::optimizations::OptimizationTarget;
use cairo_lang_lowering::optimizations::config::{LoopMetering, Optimizations};
use cairo_lang_lowering::utils::InliningStrategy;
use std::path::Path;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let (mode, named) = (args[1].as_str(), args[2].as_str());
    assert!(matches!(
        mode,
        "default" | "off" | "on" | "rollback" | "ungassed" | "ungassed-rollback" | "pair" | "quad"
    ));
    assert!(matches!(named, "named" | "raw"));
    let mut builder = RootDatabase::builder();
    if mode.starts_with("ungassed") {
        builder.skip_auto_withdraw_gas();
    }
    let options = Optimizations::enabled_with_default_movable_functions(InliningStrategy::Default)
        .with_loop_metering(match mode {
            "pair" => LoopMetering::Pair,
            "quad" => LoopMetering::Quad,
            _ => LoopMetering::Single,
        });
    let options = if mode == "default" {
        options
    } else {
        options.with_unmetered_identity_copy_elision(matches!(mode, "on" | "rollback"))
    };
    let mut db = builder
        .detect_corelib()
        .with_optimizations(options)
        .build()
        .unwrap();
    if mode.ends_with("rollback") {
        OptimizationTarget::from_allowed(|id| id != "struct_deconstruct").install(&mut db);
    }
    let inputs = setup_project(&mut db, Path::new(&args[3])).unwrap();
    let config = CompilerConfig {
        diagnostics_reporter: DiagnosticsReporter::stderr().with_crates(&inputs),
        replace_ids: named == "named",
        ..Default::default()
    };
    let ids = CrateInput::into_crate_ids(&db, inputs);
    print!("{}", compile_prepared_db_program(&db, ids, config).unwrap());
}
