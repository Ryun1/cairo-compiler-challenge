//! Extract straight-line single-cell array writes and the constant stores feeding them.
use std::collections::{BTreeMap, BTreeSet};
use std::fs::File;

use cairo_lang_casm::ap_change::ApChange;
use cairo_lang_sierra::program::{BranchTarget, Statement};
use cairo_lang_sierra_to_casm::compiler::StatementKindDebugInfo;
use cairo_lang_starknet_classes::casm_contract_class::CasmContractClass;
use cairo_lang_starknet_classes::contract_class::ContractClass;
use serde_json::json;

fn main() {
    let path = std::env::args().nth(1).unwrap();
    let c: ContractClass = serde_json::from_reader(File::open(path).unwrap()).unwrap();
    let extracted = c.extract_sierra_program(false).unwrap();
    let p = extracted.program.clone();
    let (code, debug) =
        CasmContractClass::from_contract_class_with_debug_info(c, extracted, false, usize::MAX)
            .unwrap();
    let lib: BTreeMap<_, _> = p
        .libfunc_declarations
        .iter()
        .map(|l| (l.id.id, l.long_id.generic_id.0.as_str()))
        .collect();
    let mut targets: BTreeSet<_> = p.funcs.iter().map(|f| f.entry_point.0).collect();
    for statement in &p.statements {
        if let Statement::Invocation(v) = statement {
            for b in &v.branches {
                if let BranchTarget::Statement(t) = b.target {
                    targets.insert(t.0);
                }
            }
        }
    }
    let mut groups = vec![];
    let mut group = vec![];
    let mut stores = 0;
    let mut appends = 0;
    let mut flush = |group: &mut Vec<serde_json::Value>| {
        if group.iter().filter(|r| r["op"] == "array_append").count() > 1 {
            groups.push(std::mem::take(group));
        } else {
            group.clear();
        }
    };
    for (i, stmt) in p.statements.iter().enumerate() {
        if targets.contains(&i) {
            flush(&mut group);
        }
        let Statement::Invocation(v) = stmt else {
            flush(&mut group);
            continue;
        };
        let op = lib[&v.libfunc_id.id];
        stores += usize::from(op == "store_temp");
        appends += usize::from(op == "array_append");
        if !matches!(op, "store_temp" | "dup" | "array_append") {
            flush(&mut group);
            continue;
        }
        let meta = &debug.sierra_statement_info[i];
        let StatementKindDebugInfo::Invoke(inv) = &meta.additional_kind_info else {
            panic!()
        };
        let [b] = inv.result_branch_changes.as_slice() else {
            panic!()
        };
        let ApChange::Known(ap) = b.ap_change else {
            panic!()
        };
        let span = meta.start_offset..meta.end_offset;
        let args: Vec<Vec<String>> = inv
            .ref_values
            .iter()
            .map(|x| {
                x.expression
                    .cells
                    .iter()
                    .map(|cell| cell.to_string())
                    .collect()
            })
            .collect();
        if (op == "store_temp"
            && (ap != 1 || args[0].len() != 1 || args[0][0].parse::<u128>().is_err()))
            || (op == "array_append" && args[1].len() != 1)
        {
            flush(&mut group);
            continue;
        }
        assert_eq!(v.branches[0].target, BranchTarget::Fallthrough);
        let words: Vec<_> = code.bytecode[span.clone()]
            .iter()
            .map(|w| w.value.to_string())
            .collect();
        assert!(!code.hints.iter().any(|(pc, _)| span.contains(pc)));
        if op == "dup" {
            assert!(words.is_empty() && ap == 0);
            continue;
        }
        group.push(json!({"op":op,"i":i,"pc":span.start,"delta":ap,"args":args,"words":words}));
    }
    flush(&mut group);
    println!(
        "{}",
        json!({"groups":groups,"stores":stores,"appends":appends,
        "hash":format!("{:#x}",code.compiled_class_hash())})
    );
}
