//! Probe the installed get_stakers wrapper on fresh simulated checkpoint data.
use std::path::PathBuf;

use cairo_lang_compiler::CompilerConfig;
use cairo_lang_compiler::compile_prepared_db_program;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_debug::DebugWithDb;
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_lowering::{LoweringStage, db::LoweringGroup, fmt::LoweredFormatter};
use cairo_lang_runnable_utils::builder::RunnableBuilder;
use cairo_lang_runner::{Arg, RunResultValue, SierraCasmRunner};
use cairo_lang_sierra_generator::db::SierraGenGroup;
use cairo_lang_sierra_generator::replace_ids::replace_sierra_ids_in_program;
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
        |i| matches!(i, CrateInput::Real { name, .. } if name == "staking" || name=="ledger"),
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
    let mut exports = serde_json::Map::new();
    let traces = std::env::args().nth(2).map(PathBuf::from);
    {
        let builder = RunnableBuilder::new(named.clone(), Some(Default::default())).unwrap();
        let casm = builder.casm_program();
        let info = &casm.debug_info.sierra_statement_info;
        let bytes = casm.assemble();
        for (i, f) in named.funcs.iter().enumerate() {
            let key = f.id.to_string();
            if !key.ends_with("::get_staker_staking_power_at_epoch")
                && !key.ends_with("::calculate_staker_total_staking_power")
                && !key.contains("__wrapper__StakingConsensusImpl__get_stakers")
                && !(key.contains("DivImpl::<core::integer::u256") && key.ends_with("::div"))
            {
                continue;
            }
            let first = f.entry_point.0;
            let end = named
                .funcs
                .get(i + 1)
                .map_or(named.statements.len(), |n| n.entry_point.0);
            let begin = info[first].start_offset;
            let finish = if end == named.statements.len() {
                bytes.bytecode.len()
            } else {
                info[end].start_offset
            };
            let calls = named.statements[first..end]
                .iter()
                .map(ToString::to_string)
                .filter(|s| {
                    s.starts_with("bounded_int_")
                        || s.starts_with("u128s_from_felt252")
                        || s.contains("user@starkware_utils::math::utils::mul_wide_and_div")
                })
                .collect::<Vec<_>>();
            exports.insert(
                key.clone(),
                json!({"words":finish-begin,"statements":end-first,"calls":calls}),
            );
            if let Some(root) = traces.as_ref() {
                let fid = &program.funcs[i].id;
                if let Some(body) = db.lookup_sierra_function(fid).body(&db).unwrap() {
                    for stage in [
                        LoweringStage::PreOptimizations,
                        LoweringStage::PostBaseline,
                        LoweringStage::Final,
                    ] {
                        let ir = db.lowered_body(body, stage).unwrap();
                        let text = format!(
                            "{key}\n{:?}",
                            ir.debug(&LoweredFormatter::new(&db, &ir.variables))
                        );
                        std::fs::write(root.join(format!("{}-{stage:?}.txt", fid.id)), text)
                            .unwrap();
                    }
                }
            }
        }
    }
    let runner =
        SierraCasmRunner::new(named, Some(Default::default()), Default::default(), None).unwrap();
    let setup = runner
        .find_function("ledger::Ledger::__wrapper__seed")
        .unwrap();
    let entry = runner
        .find_function(
            "staking::staking::staking::Staking::__wrapper__StakingConsensusImpl__get_stakers",
        )
        .unwrap();
    let mut results = Vec::new();
    let gas = 1_000_000_000usize;
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let args = line
            .split_whitespace()
            .map(|v| Arg::Value(v.parse::<u128>().unwrap().into()))
            .collect();
        let prepared = runner
            .run_function_with_starknet_context(
                setup,
                vec![Arg::Array(args)],
                Some(gas),
                Default::default(),
            )
            .unwrap();
        assert!(
            matches!(prepared.value, RunResultValue::Success(_)),
            "Setup failed {:?}",
            prepared.value
        );
        let run = runner
            .run_function_with_starknet_context(
                entry,
                vec![Arg::Array(vec![Arg::Value(0u32.into())])],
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
        json!({"entry":entry.id.to_string(),"results":results,"exports":exports})
    );
}
