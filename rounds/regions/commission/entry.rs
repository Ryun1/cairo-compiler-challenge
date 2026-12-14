//! Run an unmodified production entry point with deterministic oracle values.
//! The simulated dependencies live in another crate and the setup is separate.
use std::path::PathBuf;

use cairo_lang_compiler::CompilerConfig;
use cairo_lang_compiler::compile_prepared_db_program;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_runner::{Arg, RunResultValue, SierraCasmRunner};
use cairo_lang_sierra_generator::replace_ids::replace_sierra_ids_in_program;
use cairo_lang_starknet::contract::ContractInfo;
use cairo_lang_starknet_classes::keccak::starknet_keccak;
use cairo_lang_utils::ordered_hash_map::OrderedHashMap;
use serde_json::json;

mod common;

fn main() {
    let path = PathBuf::from(std::env::args().nth(1).unwrap());
    let config = common::BenchConfig {
        name: "staking",
        path: path.clone(),
        starknet: true,
        sierra_phases: false,
        main_crate: Some("staking"),
    };
    let mut db = common::build_db(&config, false);
    let mut inputs = setup_project(&mut db, &path).unwrap();
    inputs.retain(
        |i| matches!(i, CrateInput::Real { name, .. } if name == "staking" || name=="feeds"),
    );
    assert_eq!(inputs.len(), 2);
    let diagnostics_reporter = DiagnosticsReporter::stderr()
        .with_crates(&inputs)
        .allow_warnings();
    let ids = CrateInput::into_crate_ids(&db, inputs);
    let program = compile_prepared_db_program(
        &db,
        ids,
        CompilerConfig {
            diagnostics_reporter,
            ..Default::default()
        },
    )
    .unwrap();
    let named = replace_sierra_ids_in_program(&db, &program);
    let wrapper = |key: &str| {
        let name = format!("feeds::Reads::__wrapper__{key}");
        named
            .funcs
            .iter()
            .find(|f| f.id.to_string() == name)
            .unwrap_or_else(|| {
                panic!(
                    "Missing {name}, available {:?}",
                    named
                        .funcs
                        .iter()
                        .map(|f| f.id.to_string())
                        .filter(|n| n.starts_with("feeds::"))
                        .collect::<Vec<_>>()
                )
            })
            .id
            .clone()
    };
    let mut contracts = OrderedHashMap::default();
    let mut externals = OrderedHashMap::default();
    for key in ["get_epoch_info", "yearly_mint"] {
        externals.insert(starknet_keccak(key.as_bytes()).into(), wrapper(key));
    }
    contracts.insert(
        1u32.into(),
        ContractInfo {
            constructor: Some(wrapper("constructor")),
            externals,
            l1_handlers: Default::default(),
        },
    );
    let runner = SierraCasmRunner::new(named, Some(Default::default()), contracts, None).unwrap();
    let setup = runner.find_function("feeds::prepare_rewards").unwrap();
    let entry = runner.find_function("staking::reward_supplier::reward_supplier::RewardSupplier::__wrapper__RewardSupplierImpl__calculate_current_epoch_rewards").unwrap();
    let mut results = Vec::new();
    let gas = 1_000_000_000usize;
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let args = line
            .split_whitespace()
            .map(|v| Arg::Value(v.parse::<u128>().unwrap().into()))
            .collect();
        let prepared = runner
            .run_function_with_starknet_context(setup, args, Some(gas), Default::default())
            .unwrap();
        assert!(
            matches!(prepared.value, RunResultValue::Success(_)),
            "Setup failed {:?}",
            prepared.value
        );
        let run = runner
            .run_function_with_starknet_context(
                entry,
                vec![Arg::Array(vec![])],
                Some(gas),
                prepared.starknet_state,
            )
            .unwrap();
        let (status, output) = match run.value {
            RunResultValue::Success(data) => {
                let [start, end] = data.as_slice() else {
                    panic!("Invalid span {data:?}")
                };
                let first = start.to_string().parse::<usize>().unwrap();
                let last = end.to_string().parse::<usize>().unwrap();
                (
                    "ok",
                    run.memory[first..last]
                        .iter()
                        .map(|x| x.unwrap().to_string())
                        .collect::<Vec<_>>(),
                )
            }
            RunResultValue::Panic(data) => {
                ("panic", data.iter().map(ToString::to_string).collect())
            }
        };
        let gas = gas
            - run
                .gas_counter
                .unwrap()
                .to_string()
                .parse::<usize>()
                .unwrap();
        let r = run.used_resources.basic_resources;
        results.push(json!({
            "input":line,"status":status,"output":output,"gas":gas,
            "steps":r.n_steps,"holes":r.n_memory_holes,"builtins":r.builtin_instance_counter,
            "calls":run.used_resources.syscalls,"setup":prepared.used_resources.syscalls,
        }));
    }
    println!(
        "{}",
        json!({"entry":entry.id.to_string(),"results":results})
    );
}
