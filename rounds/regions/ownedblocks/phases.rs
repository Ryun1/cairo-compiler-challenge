//! Isolate one lowering pass at named stages. Program generation and all
//! hashing, formatting, cloning and verification stay outside the meter.
use std::alloc::{GlobalAlloc, Layout, System};
use std::hint::black_box;
use std::io::{BufWriter, Write};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_debug::DebugWithDb;
use cairo_lang_lowering::LoweringStage;
use cairo_lang_lowering::db::LoweringGroup;
use cairo_lang_lowering::fmt::LoweredFormatter;
use cairo_lang_sierra_generator::db::SierraGenGroup;

fn audit(db: &RootDatabase, program: &Program) {
    for stage in [
        LoweringStage::PreOptimizations,
        LoweringStage::PostBaseline,
        LoweringStage::Final,
    ] {
        let dir = std::path::PathBuf::from(std::env::args().nth(3).unwrap());
        let dump = |name| {
            let path = dir.join(format!("{stage:?}-{name}"));
            BufWriter::new(std::fs::File::create(path).unwrap())
        };
        let mut before = dump("in");
        let mut after = dump("out");
        let mut calls = 0;
        let mut requested = 0;
        let mut bodies = 0;
        let mut old_blocks = 0;
        let mut new_blocks = 0;
        let mut statements = 0;
        for f in &program.funcs {
            let Some(body) = db.lookup_sierra_function(&f.id).body(db).unwrap() else {
                continue;
            };
            let mut ir = db.lowered_body(body, stage).unwrap().clone();
            old_blocks += ir.blocks.len();
            bodies += 1;
            statements += ir.blocks.iter().map(|(_, b)| b.statements.len()).sum::<usize>();
            writeln!(
                before,
                "{:?}",
                ir.debug(&LoweredFormatter::new(db, &ir.variables))
            )
            .unwrap();
            let start = (CALLS.load(Relaxed), BYTES.load(Relaxed));
            #[cfg(reorganize)]
            cairo_lang_lowering::reorganize_blocks::reorganize_blocks(black_box(&mut ir));
            #[cfg(movement)]
            cairo_lang_lowering::optimizations::reorder_statements::reorder_statements(
                db,
                black_box(&mut ir),
            );
            calls += CALLS.load(Relaxed) - start.0;
            requested += BYTES.load(Relaxed) - start.1;
            new_blocks += ir.blocks.len();
            writeln!(
                after,
                "{:?}",
                ir.debug(&LoweredFormatter::new(db, &ir.variables))
            )
            .unwrap();
        }
        before.flush().unwrap();
        after.flush().unwrap();
        println!("{stage:?} {bodies} {statements} {old_blocks} {new_blocks} {calls} {requested}");
    }
}
