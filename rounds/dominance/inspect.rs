use cairo_lang_compiler::compile_prepared_db_program;
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::project::setup_single_file_project;
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_lowering::analysis::dominator::Dominators;
use cairo_lang_lowering::db::LoweringGroup;
use cairo_lang_lowering::{BlockId, LoweringStage};
use cairo_lang_sierra_generator::db::SierraGenGroup;
use std::hint::black_box;
use std::path::Path;
use std::time::Instant;

fn run(path: &Path) {
    let mut db = RootDatabase::builder().detect_corelib().build().unwrap();
    let input = setup_single_file_project(&mut db, path).unwrap();
    let ids = CrateInput::into_crate_ids(&db, vec![input]);
    let p = compile_prepared_db_program(&db, ids, Default::default()).unwrap();
    let mut max = 0;
    let mut selected = None;
    for f in &p.funcs {
        let Some(body) = db.lookup_sierra_function(&f.id).body(&db).unwrap() else {
            continue;
        };
        let ir = db.lowered_body(body, LoweringStage::PostBaseline).unwrap();
        if ir.blocks.len() > max {
            max = ir.blocks.len();
            selected = Some(ir);
        }
    }
    let ir = selected.unwrap();
    let check = Dominators::analyze(ir);
    let mut matrix = Vec::new();
    let mut count = 0;
    for i in 0..max {
        let node = BlockId(i);
        let explicit = check.dominators_of(node);
        let mut byte = 0_u8;
        for j in 0..max {
            let hit = check.dominates(BlockId(j), node);
            assert_eq!(hit, explicit.contains(&BlockId(j)));
            count += usize::from(hit);
            byte |= u8::from(hit) << (j % 8);
            if j % 8 == 7 || j + 1 == max {
                matrix.push(byte);
                byte = 0;
            }
        }
    }
    drop(check);
    std::fs::write(path.with_extension("bits"), matrix).unwrap();
    let reps = (120000 / (max * max)).clamp(3, 1000);
    let mut samples = Vec::new();
    for _ in 0..5 {
        let t = Instant::now();
        for _ in 0..reps {
            black_box(Dominators::analyze(black_box(ir)));
        }
        samples.push(t.elapsed().as_nanos());
    }
    println!(
        "{} {max} {count} {reps} {samples:?}",
        path.file_stem().unwrap().to_str().unwrap()
    );
}

fn main() {
    for path in std::env::args().skip(1) {
        run(Path::new(&path));
    }
}
