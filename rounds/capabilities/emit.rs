use cairo_lang_compiler::compile_prepared_db_program;
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_lowering::optimizations::OptimizationTarget;
use std::path::Path;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let mut db = RootDatabase::builder().detect_corelib().build().unwrap();
    let target = OptimizationTarget::from_allowed(|name| name != args[1]);
    target.install(&mut db);
    let inputs = setup_project(&mut db, Path::new(&args[2])).unwrap();
    let ids = CrateInput::into_crate_ids(&db, inputs);
    let program = compile_prepared_db_program(&db, ids, Default::default()).unwrap();
    assert!(
        program
            .libfunc_declarations
            .iter()
            .all(|d| d.long_id.generic_id.0 != args[1])
    );
    print!("{program}");
}
