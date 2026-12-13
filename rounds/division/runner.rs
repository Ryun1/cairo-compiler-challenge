//! Execute isolated straight-line divrem kernels with a real range-check segment.
use cairo_lang_casm::hints::Hint;
use cairo_lang_casm_run::run_function;
use cairo_lang_runner::{CairoHintProcessor, build_hints_dict};
use serde_json::{Value, json};

fn main() {
    let inputs: Vec<Value> = serde_json::from_reader(std::io::stdin().lock()).unwrap();
    let mut reports = Vec::new();
    for case in inputs {
        let mut words: Vec<_> = case["words"]
            .as_array()
            .unwrap()
            .iter()
            .map(|x| x.as_str().unwrap().parse().unwrap())
            .collect();
        let hints: Vec<(usize, Vec<Hint>)> = serde_json::from_value(case["hints"].clone()).unwrap();
        let (params, dict) = build_hints_dict(&hints);
        let mut stats = None;
        for sample in case["samples"].as_array().unwrap() {
            let expected = sample.as_array().unwrap();
            words[1] = expected[0].as_str().unwrap().parse().unwrap();
            let mut processor = CairoHintProcessor {
                runner: None,
                user_args: vec![],
                string_to_hint: dict.clone(),
                starknet_state: Default::default(),
                run_resources: Default::default(),
                syscalls_used_resources: Default::default(),
                no_temporary_segments: true,
                markers: vec![],
                panic_traceback: vec![],
            };
            let builtin = serde_json::from_str("\"range_check\"").unwrap();
            let run = run_function(
                words.iter(),
                vec![builtin],
                |_| Ok(()),
                &mut processor,
                params.clone(),
            )
            .unwrap();
            assert_eq!(run.ap - run.relocated_trace[0].ap, expected.len());
            for (i, val) in expected.iter().enumerate() {
                let cell = run.memory[run.ap - expected.len() + i].unwrap();
                assert_eq!(cell.to_string(), val.as_str().unwrap());
            }
            let cost = run.used_resources;
            assert_eq!(cost.n_steps, run.relocated_trace.len());
            let row = json!({"steps":cost.n_steps,"holes":cost.n_memory_holes,"builtins":cost.builtin_instance_counter,"words":words.len()});
            assert_eq!(stats.get_or_insert(row.clone()), &row);
        }
        reports.push(stats.unwrap());
    }
    println!("{}", json!(reports));
}
