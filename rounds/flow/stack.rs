// Include the exact private implementation from the linked checkout. The
// driver generator substitutes just the name and arguments of the update call.
use cairo_lang_sierra::ids::VarId;
use cairo_lang_sierra_generator::pre_sierra;
use std::hint::black_box;
use std::time::Instant;

#[allow(dead_code)]
mod known_stack {
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../crates/cairo-lang-sierra-generator/src/store_variables/known_stack.rs"
    ));
}

fn main() {
    for n in [64usize, 256, 1024, 4096, 16384, 32768] {
        let mut times = vec![];
        for round in 0..8 {
            let mut stack = known_stack::KnownStack::default();
            let start = Instant::now();
            for i in 0..n {
                let id = VarId::new(i as u64);
                stack.insert(id.clone(), 0);
                stack.finish_outputs(std::slice::from_ref(&id));
                black_box(&stack);
            }
            let elapsed = start.elapsed().as_nanos();
            assert_eq!(stack.get(&VarId::new(0)), Some(-(n as isize)));
            assert_eq!(stack.get(&VarId::new(n as u64 - 1)), Some(-1));
            if round > 0 {
                times.push(elapsed);
            }
        }
        println!("{n} {times:?}");
    }
}
