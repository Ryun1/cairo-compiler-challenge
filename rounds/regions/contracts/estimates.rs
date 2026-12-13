//! Only the sidecar has a counting allocator. Keep it out of timed CLI runs.
use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;

use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_diagnostics::Maybe;
use cairo_lang_lowering::db::{init_lowering_group, lowering_group_input};
use cairo_lang_lowering::ids::ConcreteFunctionWithBodyId;
use cairo_lang_runnable_utils::builder::{BuildError, RunnableBuilder};
use cairo_lang_sierra::program::Program;
use cairo_lang_sierra_generator::db::SierraGenGroup;
use cairo_lang_sierra_generator::program_generator::get_dummy_program_for_size_estimation;
use salsa::Database;

struct Meter;
#[global_allocator]
static GLOBAL: Meter = Meter;
thread_local! {
    static STATS: Cell<(usize,usize)> = const { Cell::new((0,0)) };
}

fn record(bytes: usize) {
    let _ = STATS.try_with(|s| {
        let (n, b) = s.get();
        s.set((n.wrapping_add(1), b.wrapping_add(bytes)));
    });
}

// SAFETY: transparent system allocator. Thread-local counters use no
// locks, allocations, output or panicking arithmetic.
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        // SAFETY: allocation and layout are unchanged.
        unsafe { System.alloc(layout) }
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        record(layout.size());
        // SAFETY: allocation and layout are unchanged.
        unsafe { System.alloc_zeroed(layout) }
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        // SAFETY: system allocation, original layout.
        unsafe { System.dealloc(ptr, layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        record(size.saturating_sub(layout.size()));
        // SAFETY: system allocation, original layout, unchanged size request.
        unsafe { System.realloc(ptr, layout, size) }
    }
}

pub fn install(db: &mut RootDatabase) {
    let options = lowering_group_input(db).optimizations(db).clone().unwrap();
    init_lowering_group(db, options, Some(estimate));
}

fn full(program: Program) -> Result<usize, BuildError> {
    let runner = RunnableBuilder::new(program, None)?;
    Ok(runner
        .casm_program()
        .instructions
        .iter()
        .map(|i| i.body.op_size())
        .sum())
}

fn estimate(db: &dyn Database, id: ConcreteFunctionWithBodyId<'_>) -> Maybe<isize> {
    // Resolve any recursive lowering first, outside measured allocations.
    db.function_with_body_sierra(id)?;
    let (n0, b0) = STATS.get();
    let program = get_dummy_program_for_size_estimation(db, id)?;
    let dummies = program.funcs.len() - 1;
    let statements = program.statements.len();
    let (n1, b1) = STATS.get();
    #[cfg(compact)]
    let result = RunnableBuilder::instruction_size(&program);
    #[cfg(not(compact))]
    let result = full(program);
    let (n2, b2) = STATS.get();
    #[cfg(compact)]
    {
        let reference = full(program);
        assert_eq!(format!("{reference:?}"), format!("{result:?}"));
    }
    let total = match result {
        Ok(words) => words,
        Err(err) if err.is_ap_overflow_error() => {
            println!("overflow {statements} {dummies}");
            return Ok(isize::MAX);
        }
        Err(err) => panic!("{err}"),
    };
    let size = isize::try_from(total - dummies * 3).unwrap();
    println!(
        "estimate {statements} {dummies} {total} {size} {} {} {} {}",
        n1 - n0,
        b1 - b0,
        n2 - n1,
        b2 - b1
    );
    Ok(size)
}
