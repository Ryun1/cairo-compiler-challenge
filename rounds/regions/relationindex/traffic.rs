// Standalone client. Forward each call unchanged to the process allocator.
// Count requests, not peak live storage. No instrumentation in the compiler.
use std::alloc::{GlobalAlloc, Layout, System};
use std::hint::black_box;
use std::io::Write;
use std::path::Path;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

use cairo_lang_compiler::compile_prepared_db_program;
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::project::setup_single_file_project;
use cairo_lang_debug::DebugWithDb;
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_lowering::LoweringStage;
use cairo_lang_lowering::db::LoweringGroup;
use cairo_lang_lowering::fmt::LoweredFormatter;
use cairo_lang_lowering::optimizations::reorder_statements::reorder_statements;
use cairo_lang_lowering::optimizations::variable_forwarding::variable_forwarding;
use cairo_lang_sierra_generator::db::SierraGenGroup;

struct Meter;
#[global_allocator]
static GLOBAL: Meter = Meter;
static CALLS: AtomicUsize = AtomicUsize::new(0);
static BYTES: AtomicUsize = AtomicUsize::new(0);

fn record(bytes: usize) {
    CALLS.fetch_add(1, Relaxed);
    BYTES.fetch_add(bytes, Relaxed);
}

// SAFETY: a transparent wrapper around System. No logging, allocation,
// panicking arithmetic or locks in the counters.
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        // SAFETY: layout and ownership pass through unchanged.
        unsafe { System.alloc(layout) }
    }

    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        // SAFETY: layout and ownership pass through unchanged.
        unsafe { System.alloc_zeroed(layout) }
    }

    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        // SAFETY: ptr originated from System under the same layout.
        unsafe { System.dealloc(ptr, layout) }
    }

    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, new_size: usize) -> *mut u8 {
        record(new_size.saturating_sub(layout.size()));
        // SAFETY: same allocation, layout and requested size supplied by the caller.
        unsafe { System.realloc(ptr, layout, new_size) }
    }
}

fn run(path: &Path) {
    let mut db = RootDatabase::builder().detect_corelib().build().unwrap();
    let input = setup_single_file_project(&mut db, path).unwrap();
    let ids = CrateInput::into_crate_ids(&db, vec![input]);
    let p = compile_prepared_db_program(&db, ids, Default::default()).unwrap();
    let mut output =
        std::io::BufWriter::new(std::fs::File::create(path.with_extension("out")).unwrap());
    let mut inputs =
        std::io::BufWriter::new(std::fs::File::create(path.with_extension("in")).unwrap());
    let mut stats = vec![];
    for f in &p.funcs {
        let Some(body) = db.lookup_sierra_function(&f.id).body(&db).unwrap() else {
            continue;
        };
        let mut ir = db
            .lowered_body(body, LoweringStage::PostBaseline)
            .unwrap()
            .clone();
        reorder_statements(&db, &mut ir);
        writeln!(
            inputs,
            "{:?}",
            ir.debug(&LoweredFormatter::new(&db, &ir.variables))
        )
        .unwrap();
        let mut warm = ir.clone();
        variable_forwarding(&db, &mut warm);
        let start = (CALLS.load(Relaxed), BYTES.load(Relaxed));
        variable_forwarding(&db, black_box(&mut ir));
        let calls = CALLS.load(Relaxed) - start.0;
        let bytes = BYTES.load(Relaxed) - start.1;
        assert_eq!(warm, ir);
        stats.push([ir.blocks.len(), calls, bytes]);
        writeln!(
            output,
            "{:?}",
            ir.debug(&LoweredFormatter::new(&db, &ir.variables))
        )
        .unwrap();
    }
    println!("{} {stats:?}", path.file_stem().unwrap().to_str().unwrap());
}

fn main() {
    for path in std::env::args().skip(1) {
        run(Path::new(&path));
    }
}
