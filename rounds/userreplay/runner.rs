// A single VM and gas model for both Sierra images. Only ordinary,
// stateless calls are accepted. The Python side checks type layouts.
use cairo_lang_runner::{Arg, RunResultValue, SierraCasmRunner};
use cairo_lang_sierra::ProgramParser;
use starknet_types_core::felt::Felt;
use std::io::{self, BufRead};

fn field(s: &str) -> Felt {
    let n = Felt::from_dec_str(s).expect("field");
    assert_eq!(s, n.to_string(), "non-canonical input");
    n
}

fn parse(arg: &str) -> Arg {
    if let Some(elements) = arg.strip_prefix('[') {
        let body = elements.strip_suffix(']').expect("unterminated array");
        if body.is_empty() {
            Arg::Array(Vec::new())
        } else {
            Arg::Array(body.split(',').map(|s| Arg::Value(field(s))).collect())
        }
    } else {
        Arg::Value(field(arg))
    }
}

fn print_success(shape: &str, vals: &[Felt], memory: &[Option<Felt>]) {
    let mut iter = vals.iter();
    for ch in shape.chars() {
        match ch {
            'v' => print!(" {}", iter.next().expect("missing scalar")),
            'a' => {
                let mut address = || {
                    iter.next()
                        .expect("missing address")
                        .to_string()
                        .parse::<usize>()
                        .expect("invalid address")
                };
                let left = address();
                let right = address();
                let segment = memory.get(left..right).expect("invalid segment");
                print!(" [");
                for (i, v) in segment.iter().enumerate() {
                    if i > 0 {
                        print!(",");
                    }
                    print!("{}", v.expect("hole in returned array"));
                }
                print!("]");
            }
            _ => panic!("unsupported layout"),
        }
    }
    assert!(iter.next().is_none(), "unexpected return words");
}

fn main() {
    let image = std::fs::read_to_string(std::env::args().nth(1).unwrap()).unwrap();
    let program = ProgramParser::new().parse(&image).expect("Sierra parse");
    let functions = program.funcs.clone();
    let runner = SierraCasmRunner::new(program, Some(Default::default()), Default::default(), None)
        .expect("Sierra runner");
    for (i, record) in io::stdin().lock().lines().enumerate() {
        let line = record.unwrap();
        let mut fields = line.split_ascii_whitespace();
        let ordinal: usize = fields.next().unwrap().parse().unwrap();
        let budget: usize = fields.next().unwrap().parse().unwrap();
        let layout = fields.next().unwrap();
        let args = fields.map(parse).collect();
        let result = runner
            .run_function_with_starknet_context(
                &functions[ordinal],
                args,
                Some(budget),
                Default::default(),
            )
            .expect("VM call");
        assert!(
            result.used_resources.syscalls.is_empty(),
            "unexpected syscall"
        );
        let resources = result.used_resources.basic_resources;
        let mut counters = resources
            .builtin_instance_counter
            .into_iter()
            .map(|(k, n)| format!("{k:?}={n}"))
            .collect::<Vec<_>>();
        counters.sort_unstable();
        let left = result.gas_counter.map_or("-".to_owned(), |g| g.to_string());
        print!(
            "{i} {ordinal} {} {} {left} [{}] ",
            resources.n_steps,
            resources.n_memory_holes,
            counters.join(",")
        );
        match result.value {
            RunResultValue::Panic(cells) => {
                print!("panic");
                for x in cells {
                    print!(" {x}");
                }
            }
            RunResultValue::Success(cells) => {
                print!("ok");
                print_success(layout, &cells, &result.memory);
            }
        }
        println!();
    }
}
