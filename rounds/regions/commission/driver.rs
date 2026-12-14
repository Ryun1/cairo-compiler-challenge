//! Compile the pinned project at its ordinary crate boundary. Call
//! the installed utility functions directly, with their original bodies.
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
use cairo_lang_starknet::compile::compile_contract_in_prepared_db;
use cairo_lang_starknet_classes::casm_contract_class::CasmContractClass;
use serde_json::json;

mod common;

fn main() {
    let path = PathBuf::from(std::env::args().nth(1).unwrap());
    let output = PathBuf::from(std::env::args().nth(2).unwrap());
    let config = common::BenchConfig {
        name: "staking",
        path: path.clone(),
        starknet: true,
        sierra_phases: false,
        main_crate: Some("staking"),
    };
    let mut db = common::build_db(&config, false);
    let mut inputs = setup_project(&mut db, &path).unwrap();
    inputs.retain(|i| matches!(i, CrateInput::Real { name, .. } if name == "staking"));
    assert_eq!(inputs.len(), 1);
    let diagnostics_reporter = DiagnosticsReporter::ignoring()
        .with_crates(&inputs)
        .allow_warnings();
    let ids = CrateInput::into_crate_ids(&db, inputs.clone());
    let program = compile_prepared_db_program(
        &db,
        ids.clone(),
        CompilerConfig {
            diagnostics_reporter,
            ..Default::default()
        },
    )
    .unwrap();
    let named = replace_sierra_ids_in_program(&db, &program);
    std::fs::write(output.join("project.sierra"), format!("{program}\n")).unwrap();
    let mut names = String::new();
    for (original, function) in program.funcs.iter().zip(&named.funcs) {
        let name = function.id.to_string();
        names.push_str(&format!(
            "{} {} {name}\n",
            original.id.id, function.entry_point.0
        ));
        if ![
            "compute_commission",
            "compute_rewards_rounded",
            "mul_wide_and_",
            "calculate_btc_rewards",
            "ceil_of_division",
            "split_rewards_with",
        ]
        .iter()
        .any(|needle| name.contains(needle))
        {
            continue;
        }
        let Some(body) = db.lookup_sierra_function(&original.id).body(&db).unwrap() else {
            continue;
        };
        for stage in [
            LoweringStage::PreOptimizations,
            LoweringStage::PostBaseline,
            LoweringStage::Final,
        ] {
            let ir = db.lowered_body(body, stage).unwrap();
            let path = output.join(format!("{}-{stage:?}.txt", original.id.id));
            std::fs::write(
                path,
                format!(
                    "{name}\n{:?}",
                    ir.debug(&LoweredFormatter::new(&db, &ir.variables))
                ),
            )
            .unwrap();
        }
    }
    std::fs::write(output.join("names"), names).unwrap();
    let mut exports = serde_json::Map::new();
    {
        let builder = RunnableBuilder::new(named.clone(), Some(Default::default())).unwrap();
        let casm = builder.casm_program();
        let info = &casm.debug_info.sierra_statement_info;
        let assembly = casm.assemble();
        for (i, f) in named.funcs.iter().enumerate() {
            let key = f.id.to_string();
            if !key.contains("::utils::compute_commission_amount_rounded_")
                && !key.ends_with("::utils::compute_rewards_rounded_down")
            {
                continue;
            }
            let first = f.entry_point.0;
            let end = named.funcs[i + 1].entry_point.0;
            assert!(first < end);
            let si = named.statements[first..end]
                .iter()
                .map(ToString::to_string)
                .collect::<Vec<_>>();
            let instructions =
                &casm.instructions[info[first].instruction_idx..info[end].instruction_idx];
            let ca = instructions
                .iter()
                .map(ToString::to_string)
                .collect::<Vec<_>>();
            let start = info[first].start_offset;
            let finish = info[end].start_offset;
            let words = assembly.bytecode[start..finish]
                .iter()
                .map(ToString::to_string)
                .collect::<Vec<_>>();
            let hints = assembly
                .hints
                .iter()
                .filter_map(|(pc, items)| {
                    (start <= *pc && *pc < finish).then(|| (*pc - start, items.len()))
                })
                .collect::<Vec<_>>();
            exports.insert(
                key,
                json!({"sierra":si,"casm":ca,"words":words,"hints":hints}),
            );
        }
    }
    let mut classes = serde_json::Map::new();
    for name in [
        "staking::staking::staking::Staking",
        "staking::reward_supplier::reward_supplier::RewardSupplier",
    ] {
        let compiler = CompilerConfig {
            diagnostics_reporter: DiagnosticsReporter::ignoring()
                .with_crates(&inputs)
                .allow_warnings(),
            ..Default::default()
        };
        let class =
            compile_contract_in_prepared_db(&db, Some(name), ids.clone(), compiler).unwrap();
        let sierra = class.extract_sierra_program(false).unwrap();
        let unsupported = sierra.validate_version_compatible(Default::default()).err();
        let abi = class.abi.as_ref().unwrap().clone();
        let entries = class.entry_points_by_type.clone();
        let words = class.sierra_program.len();
        let compiled =
            CasmContractClass::from_contract_class(class, sierra, false, usize::MAX).unwrap();
        classes.insert(
            name.to_owned(),
            json!({
                "sierra":words,"words":compiled.bytecode.len(),"abi":abi,"entries":entries,
                "hash":format!("{:#x}",compiled.compiled_class_hash()),
                "unsupported":unsupported.map(|e|e.to_string())
            }),
        );
    }
    let mut rows = vec![];
    let functions = program.funcs.len();
    let statements = program.statements.len();
    let runner =
        SierraCasmRunner::new(named, Some(Default::default()), Default::default(), None).unwrap();
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let mut values = line.split_whitespace();
        let name = values.next().unwrap();
        let func = runner.find_function(name).unwrap();
        let args = values
            .map(|v| Arg::Value(v.parse::<u128>().unwrap().into()))
            .collect();
        let gas = 1_000_000_000usize;
        let result = runner
            .run_function_with_starknet_context(func, args, Some(gas), Default::default())
            .unwrap();
        let (kind, values) = match result.value {
            RunResultValue::Success(data) => ("ok", data),
            RunResultValue::Panic(data) => ("panic", data),
        };
        let remaining = result
            .gas_counter
            .map(|n| n.to_string().parse::<usize>().unwrap());
        let charge = remaining
            .map(|r| gas - r)
            .or_else(|| runner.initial_required_gas(func))
            .unwrap();
        let resources = result.used_resources.basic_resources;
        assert!(result.used_resources.syscalls.is_empty());
        rows.push(json!({
            "input": line,
            "function": func.id.to_string(),
            "status": kind,
            "result": values.iter().map(ToString::to_string).collect::<Vec<_>>(),
            "gas": charge,
            "steps": resources.n_steps,
            "holes": resources.n_memory_holes,
            "builtins": resources.builtin_instance_counter,
        }));
    }
    println!(
        "{}",
        json!({"functions":functions, "statements":statements, "samples": rows,"exports": exports,"classes": classes})
    );
}
