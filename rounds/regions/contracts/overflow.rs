//! A live AP-relative reference starts at -1 and crosses the i16 lower bound.
use cairo_lang_runnable_utils::builder::RunnableBuilder;
use cairo_lang_sierra::ProgramParser;

fn main() {
    for count in [32767, 32768, 32769] {
        let mut source = String::from(
            "type felt252 = felt252;
             libfunc store = store_temp<felt252>;
             libfunc drop = drop<felt252>;
             store([0]) -> ([0]);\n",
        );
        for _ in 1..count {
            source.push_str("store([1]) -> ([1]);\n");
        }
        source.push_str(
            "drop([0]) -> (); return([1]); main@0([0]: felt252, [1]: felt252) -> (felt252);",
        );
        let program = ProgramParser::new().parse(&source).unwrap();
        #[cfg(compact)]
        let compact = RunnableBuilder::instruction_size(&program);
        let full = RunnableBuilder::new(program, None).map(|r| {
            r.casm_program()
                .instructions
                .iter()
                .map(|i| i.body.op_size())
                .sum::<usize>()
        });
        #[cfg(compact)]
        assert_eq!(format!("{compact:?}"), format!("{full:?}"));
        if count > 32768 {
            assert!(full.as_ref().unwrap_err().is_ap_overflow_error());
        } else {
            assert_eq!(*full.as_ref().unwrap(), count + 1);
        }
        println!("{count} {full:?}");
    }
}
