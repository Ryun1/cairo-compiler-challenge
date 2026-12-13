//! Run the same release compiler at either explicit per-function budget.
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_compiler::{CompilerConfig, compile_prepared_db_program};
use cairo_lang_filesystem::ids::CrateInput;
use std::path::Path;

fn main() {
    let mut args = std::env::args().skip(1);
    let width: usize = args.next().unwrap().parse().unwrap();
    let path = args.next().unwrap();
    assert!(args.next().is_none());
    let mut db = RootDatabase::builder().detect_corelib().build().unwrap();
    use cairo_lang_sierra_generator::db::{ReductionWidth, set_reduction_width};
    db.set_stack_loop_budget(512);
    set_reduction_width(&mut db, match width {
        1 => ReductionWidth::Scalar,
        8 => ReductionWidth::Eight,
        16 => ReductionWidth::Sixteen,
        _ => panic!("Invalid width"),
    });
    let crates = setup_project(&mut db, Path::new(&path)).unwrap();
    let ids = CrateInput::into_crate_ids(&db, crates);
    let compiled = compile_prepared_db_program(&db, ids, CompilerConfig::default()).unwrap();
    print!("{compiled}");
}
