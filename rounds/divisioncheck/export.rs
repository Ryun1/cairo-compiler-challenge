//! Export the unmodified contract's bounded divisions, preserving caller
//! locations and actual stack references. The compilation harness follows
//! regions/commission/driver.rs and the extraction follows division/extract.rs.
use std::collections::BTreeMap;
use std::path::PathBuf;

use cairo_lang_casm::ap_change::ApChange;
use cairo_lang_compiler::CompilerConfig;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_sierra::ids::ConcreteTypeId;
use cairo_lang_sierra::program::{BranchTarget, GenericArg, Statement};
use cairo_lang_sierra_to_casm::compiler::StatementKindDebugInfo;
use cairo_lang_sierra_to_casm::invocations::ApTrackingChange;
use cairo_lang_starknet::compile::compile_contract_in_prepared_db;
use cairo_lang_starknet_classes::casm_contract_class::CasmContractClass;
use cairo_lang_starknet_classes::keccak::starknet_keccak;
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
    inputs.retain(|i| matches!(i, CrateInput::Real { name, .. } if name == "staking"));
    assert_eq!(inputs.len(), 1);
    let ids = CrateInput::into_crate_ids(&db, inputs.clone());
    let compiler = CompilerConfig {
        diagnostics_reporter: DiagnosticsReporter::ignoring()
            .with_crates(&inputs)
            .allow_warnings(),
        ..Default::default()
    };
    let name = "staking::staking::staking::Staking";
    let class = compile_contract_in_prepared_db(&db, Some(name), ids, compiler).unwrap();
    let requested = starknet_keccak(b"get_stakers");
    let entry = class
        .entry_points_by_type
        .external
        .iter()
        .find(|e| e.selector == requested)
        .unwrap()
        .function_idx;
    let sierra = class.extract_sierra_program(false).unwrap();
    sierra
        .validate_version_compatible(Default::default())
        .unwrap();
    let program = sierra.program.clone();
    let (casm, debug) =
        CasmContractClass::from_contract_class_with_debug_info(class, sierra, false, usize::MAX)
            .unwrap();
    let info = &debug.sierra_statement_info;
    assert_eq!(info.len(), program.statements.len());
    let names: BTreeMap<_, _> = program
        .type_declarations
        .iter()
        .map(|d| (d.id.id, &d.long_id))
        .collect();
    let libs: BTreeMap<_, _> = program
        .libfunc_declarations
        .iter()
        .map(|d| (d.id.id, &d.long_id))
        .collect();
    let ty = |id: &ConcreteTypeId| names[&id.id].to_string();
    let functions: Vec<_> = program
        .funcs
        .iter()
        .map(|f| {
            let pc = f.entry_point.0;
            (f.id.id, pc, info[pc].start_offset)
        })
        .collect();
    let class_pc = casm
        .entry_points_by_type
        .external
        .iter()
        .find(|e| e.selector == requested)
        .unwrap()
        .offset;
    assert_eq!(functions[entry].2, class_pc);
    let mut calls = vec![];
    let mut rows = vec![];
    for (i, stmt) in program.statements.iter().enumerate() {
        let Statement::Invocation(inv) = stmt else {
            continue;
        };
        let row = &info[i];
        let lib = libs[&inv.libfunc_id.id];
        if lib.generic_id.0.as_str() == "function_call" {
            let [GenericArg::UserFunc(id)] = lib.generic_args.as_slice() else {
                panic!()
            };
            calls.push((i, row.start_offset, row.end_offset, id.id));
        }
        if lib.generic_id.0.as_str() != "bounded_int_div_rem" {
            continue;
        }
        let StatementKindDebugInfo::Invoke(call) = &row.additional_kind_info else {
            panic!()
        };
        let [branch] = inv.branches.as_slice() else {
            panic!()
        };
        assert_eq!(branch.target, BranchTarget::Fallthrough);
        let [out] = call.result_branch_changes.as_slice() else {
            panic!()
        };
        assert_eq!(out.ap_tracking_change, ApTrackingChange::None);
        let ApChange::Known(delta) = out.ap_change else {
            panic!()
        };
        let [rc, x, d] = call.ref_values.as_slice() else {
            panic!()
        };
        let [rc1, q, r] = out.refs.as_slice() else {
            panic!()
        };
        assert_eq!(rc.ty, rc1.ty);
        assert_eq!(ty(&rc.ty), "RangeCheck");
        let nz = names[&d.ty.id];
        assert_eq!(nz.generic_id.0.as_str(), "NonZero");
        let [GenericArg::Type(divisor)] = nz.generic_args.as_slice() else {
            panic!()
        };
        assert_eq!(
            lib.generic_args,
            [
                GenericArg::Type(x.ty.clone()),
                GenericArg::Type(divisor.clone())
            ]
        );
        let types = [ty(&x.ty), ty(divisor), ty(&q.ty), ty(&r.ty)];
        let refs = [
            &rc.expression,
            &x.expression,
            &d.expression,
            &rc1.expression,
            &q.expression,
            &r.expression,
        ]
        .map(|e| {
            let [v] = e.cells.as_slice() else { panic!() };
            v.to_string()
        });
        rows.push(json!({"stmt":i,"pc":row.start_offset,"end":row.end_offset,
                          "ap":delta,"types":types,"refs":refs}));
    }
    // Keep the entire class including bytecode segment lengths and hint metadata.
    println!(
        "{}",
        json!({"name":name,"hash":format!("{:#x}",casm.compiled_class_hash()),
      "selector":format!("{requested:#x}"),"entry":entry,"class":casm,
      "functions":functions,"calls":calls,"rows":rows})
    );
}
