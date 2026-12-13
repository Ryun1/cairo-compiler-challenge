//! Run one explicit loop-metering policy and dump the generated loop units.
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_compiler::{CompilerConfig, compile_prepared_db_program};
use cairo_lang_debug::DebugWithDb;
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_lowering::LoweringStage;
use cairo_lang_lowering::db::LoweringGroup;
use cairo_lang_lowering::fmt::LoweredFormatter;
use cairo_lang_lowering::optimizations::config::{LoopMetering, Optimizations};
use cairo_lang_lowering::utils::InliningStrategy;
use cairo_lang_sierra_generator::db::SierraGenGroup;
use std::path::Path;

fn main() {
    let mut args = std::env::args().skip(1);
    let policy = match args.next().unwrap().as_str() {
        "1" => LoopMetering::Single,
        "2" => LoopMetering::Pair,
        "4" => LoopMetering::Quad,
        _ => panic!("invalid policy"),
    };
    let path = args.next().unwrap();
    assert!(args.next().is_none());
    let options = Optimizations::enabled_with_default_movable_functions(InliningStrategy::Default)
        .with_loop_metering(policy);
    let mut db = RootDatabase::builder()
        .detect_corelib()
        .with_optimizations(options)
        .build()
        .unwrap();
    let crates = setup_project(&mut db, Path::new(&path)).unwrap();
    let ids = CrateInput::into_crate_ids(&db, crates);
    let compiled = compile_prepared_db_program(&db, ids, CompilerConfig::default()).unwrap();
    for f in &compiled.funcs {
        let id = db.lookup_sierra_function(&f.id);
        let Some(body) = id.body(&db).unwrap() else {
            continue;
        };
        let name = body.full_path(&db);
        if !name.contains("{loop#") {
            continue;
        }
        for (tag, stage) in [
            ("mono", LoweringStage::Monomorphized),
            ("pre", LoweringStage::PreOptimizations),
        ] {
            let unit = db.lowered_body(body, stage).unwrap();
            let ctx = LoweredFormatter::new(&db, &unit.variables);
            eprintln!("UNIT {} {tag} {name}", f.id.id);
            for (idx, v) in unit.variables.iter() {
                eprintln!(
                    "VAR {} {} {} {}",
                    idx.index(),
                    v.info.droppable.is_ok(),
                    v.info.copyable.is_ok(),
                    v.ty.format(&db)
                );
            }
            eprintln!("{:?}", unit.debug(&ctx));
        }
    }
    print!("{compiled}");
}
