use std::collections::{BTreeMap, BTreeSet};
use std::fs::File;

use cairo_lang_casm::ap_change::ApChange;
use cairo_lang_sierra::ids::ConcreteTypeId;
use cairo_lang_sierra::program::{BranchTarget, GenericArg, Statement};
use cairo_lang_sierra_to_casm::compiler::StatementKindDebugInfo;
use cairo_lang_sierra_to_casm::invocations::ApTrackingChange;
use cairo_lang_starknet_classes::casm_contract_class::CasmContractClass;
use cairo_lang_starknet_classes::contract_class::ContractClass;
use serde_json::json;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let class: ContractClass = serde_json::from_reader(File::open(&args[1]).unwrap()).unwrap();
    let extracted = class.extract_sierra_program(false).unwrap();
    let program = extracted.program.clone();
    let (casm, debug) =
        CasmContractClass::from_contract_class_with_debug_info(class, extracted, false, usize::MAX)
            .unwrap();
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
    let mut rows = Vec::new();
    let info = &debug.sierra_statement_info;
    assert_eq!(info.len(), program.statements.len());
    let mut targets: BTreeSet<_> = program.funcs.iter().map(|f| f.entry_point.0).collect();
    for stmt in &program.statements {
        if let Statement::Invocation(inv) = stmt {
            for branch in &inv.branches {
                if let BranchTarget::Statement(pc) = branch.target {
                    targets.insert(pc.0);
                }
            }
        }
    }
    let mut previous = None;
    for (i, stmt) in program.statements.iter().enumerate() {
        let Statement::Invocation(inv) = stmt else {
            continue;
        };
        let lib = libs[&inv.libfunc_id.id];
        if lib.generic_id.0.as_str() != "bounded_int_div_rem" {
            continue;
        }
        let row = &info[i];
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
        let cells = [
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
        let span = row.start_offset..row.end_offset;
        let words: Vec<_> = casm.bytecode[span.clone()]
            .iter()
            .map(|w| w.value.to_string())
            .collect();
        let hints: Vec<_> = casm
            .hints
            .iter()
            .filter(|(pc, _)| span.contains(pc))
            .collect();
        // Allow intervening erased operations only. No jump or separate
        // function can enter the middle of an eligible chain.
        let straight = previous.is_some_and(|prev: usize| {
            info[prev].end_offset == row.start_offset
                && targets.range((prev + 1)..=i).next().is_none()
                && (prev + 1..i).all(|j| {
                    let Statement::Invocation(v) = &program.statements[j] else {
                        return false;
                    };
                    let [b] = v.branches.as_slice() else {
                        return false;
                    };
                    let StatementKindDebugInfo::Invoke(meta) = &info[j].additional_kind_info else {
                        return false;
                    };
                    let [change] = meta.result_branch_changes.as_slice() else {
                        return false;
                    };
                    b.target == BranchTarget::Fallthrough
                        && change.ap_change == ApChange::Known(0)
                        && info[j].start_offset == info[j].end_offset
                })
        });
        previous = Some(i);
        rows.push(json!({"straight":straight,"i":i,"pc":span.start,"ap":delta,"types":types,"cells":cells,"words":words,"hints":hints}));
    }
    println!(
        "{}",
        json!({"hash":format!("{:#x}",casm.compiled_class_hash()),"rows":rows})
    );
}
