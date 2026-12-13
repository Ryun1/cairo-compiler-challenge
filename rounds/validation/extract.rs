use std::collections::BTreeMap;
use std::fs::File;

use cairo_lang_casm::ap_change::ApChange;
use cairo_lang_sierra::ids::ConcreteTypeId;
use cairo_lang_sierra::program::{
    BranchTarget, ConcreteLibfuncLongId, GenericArg, Program, Statement, StatementIdx,
};
use cairo_lang_sierra_to_casm::compiler::{
    InvokeStatementDebugInfo, SierraStatementDebugInfo, StatementKindDebugInfo,
};
use cairo_lang_sierra_to_casm::invocations::ApTrackingChange;
use cairo_lang_starknet_classes::casm_contract_class::CasmContractClass;
use cairo_lang_starknet_classes::contract_class::ContractClass;
use serde_json::{Value, json};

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
    let mut casts = Vec::new();
    let mut counts = BTreeMap::new();
    let info = &debug.sierra_statement_info;
    assert_eq!(info.len(), program.statements.len());
    let view = View {
        program: &program,
        info,
        casm: &casm,
        libs,
    };
    for (i, stmt) in program.statements.iter().enumerate() {
        let Statement::Invocation(inv) = stmt else {
            continue;
        };
        let lib = view.libs[&inv.libfunc_id.id];
        let name = lib.generic_id.0.as_str();
        *counts.entry(name).or_insert(0_u32) += 1;
        if !matches!(
            name,
            "upcast" | "bounded_int_mul" | "bounded_int_add" | "bounded_int_sub"
        ) {
            continue;
        }
        let call = view.invocation(i);
        let [out] = call.result_branch_changes.as_slice() else {
            panic!("not a single result branch at {i}")
        };
        let [r] = out.refs.as_slice() else {
            panic!("expected a scalar at {i}")
        };
        let [branch] = inv.branches.as_slice() else {
            panic!("not a single branch at {i}")
        };
        assert_eq!(branch.target, BranchTarget::Fallthrough);
        assert_eq!(out.ap_change, ApChange::Known(0));
        assert_eq!(out.ap_tracking_change, ApTrackingChange::None);
        assert_eq!(info[i].start_offset, info[i].end_offset);
        let args = |l: &ConcreteTypeId, r: &ConcreteTypeId| {
            [GenericArg::Type(l.clone()), GenericArg::Type(r.clone())]
        };
        if name == "upcast" {
            let [a] = call.ref_values.as_slice() else {
                panic!("expected one upcast input at {i}")
            };
            assert_eq!(lib.generic_args, args(&a.ty, &r.ty));
            let [x] = a.expression.cells.as_slice() else {
                panic!("non-scalar upcast at {i}")
            };
            let [y] = r.expression.cells.as_slice() else {
                panic!("non-scalar upcast at {i}")
            };
            assert_eq!(x, y);
            casts.push(json!([
                i,
                ty(&a.ty),
                ty(&r.ty),
                x.to_string(),
                y.to_string()
            ]));
            continue;
        }
        let [a, b] = call.ref_values.as_slice() else {
            panic!("expected two inputs at {i}")
        };
        assert_eq!(lib.generic_args, args(&a.ty, &b.ty));
        let inputs = [&a.expression, &b.expression, &r.expression].map(|e| {
            let [cell] = e.cells.as_slice() else { panic!() };
            cell.to_string()
        });
        let [result] = branch.results.as_slice() else {
            panic!("wrong result count at {i}")
        };
        let uses = view.uses(i, result.id);
        rows.push(json!([
            i,
            name,
            [ty(&a.ty), ty(&b.ty), ty(&r.ty)],
            inputs,
            uses
        ]));
    }
    let report = json!({"hash":format!("{:#x}",casm.compiled_class_hash()),"counts":counts,"rows":rows,"casts":casts});
    println!("{report}");
}

struct View<'a> {
    program: &'a Program,
    info: &'a [SierraStatementDebugInfo],
    casm: &'a CasmContractClass,
    libs: BTreeMap<u64, &'a ConcreteLibfuncLongId>,
}

impl View<'_> {
    fn invocation(&self, i: usize) -> &InvokeStatementDebugInfo {
        match &self.info[i].additional_kind_info {
            StatementKindDebugInfo::Invoke(c) => c,
            _ => panic!("missing invocation metadata at {i}"),
        }
    }

    // A Sierra result can remain deferred across branches, casts and
    // aggregate construction. Follow the variable and cell on every path.
    fn uses(&self, i: usize, result: u64) -> Vec<Value> {
        let mut uses = vec![];
        let mut pending = vec![(i + 1, result, 0usize, 0usize)];
        let mut visited = BTreeMap::new();
        while let Some((j, var, cell, delta)) = pending.pop() {
            if let Some(old) = visited.insert((j, var, cell), delta) {
                assert_eq!(old, delta);
                continue;
            }
            let Statement::Invocation(next) = &self.program.statements[j] else {
                panic!("escaped at {i} -> {j}")
            };
            let c = self.invocation(j);
            let op = self.libs[&next.libfunc_id.id].generic_id.0.as_str();
            assert_eq!(next.branches.len(), c.result_branch_changes.len());
            if let Some(k) = next.args.iter().position(|arg| arg.id == var) {
                assert_eq!(next.args.iter().filter(|arg| arg.id == var).count(), 1);
                let expr = &c.ref_values[k].expression.cells;

                let [transfer] = next.branches.as_slice() else {
                    panic!("branching use {op}")
                };
                let changes = &c.result_branch_changes[0];
                let dest = StatementIdx(j).next(transfer.target).0;
                if matches!(op, "store_temp" | "store_local") {
                    let temp = op == "store_temp";
                    assert_eq!(k, usize::from(!temp));
                    uses.push(self.store(j, delta, cell, temp));
                    continue;
                }
                assert_eq!(changes.ap_change, ApChange::Known(0));
                assert_eq!(self.info[j].start_offset, self.info[j].end_offset);
                let flat = cell
                    + c.ref_values[..k]
                        .iter()
                        .map(|v| v.expression.cells.len())
                        .sum::<usize>();
                assert!(dest > j, "cyclic forwarding is outside this certificate");
                let mut forward = |n: usize, idx: usize| {
                    assert_eq!(changes.refs[n].expression.cells[idx], expr[cell]);
                    pending.push((dest, transfer.results[n].id, idx, delta));
                };
                match op {
                    "upcast" | "rename" => forward(0, cell),
                    "struct_construct" => forward(0, flat),
                    "enum_init" => forward(
                        0,
                        changes.refs[0].expression.cells.len() - expr.len() + cell,
                    ),
                    "struct_deconstruct" => {
                        let mut left = cell;
                        let n = changes
                            .refs
                            .iter()
                            .position(|v| {
                                if left < v.expression.cells.len() {
                                    true
                                } else {
                                    left -= v.expression.cells.len();
                                    false
                                }
                            })
                            .unwrap();
                        forward(n, left);
                    }
                    "dup" => {
                        forward(0, cell);
                        forward(1, cell);
                    }
                    "drop" => uses.push(json!([j, delta, expr[cell].to_string()])),
                    _ => panic!("unhandled {i} -> {j}: {op}"),
                }
            } else {
                assert!(!next.branches.is_empty());
                for (edge, changes) in next.branches.iter().zip(&c.result_branch_changes) {
                    assert!(edge.results.iter().all(|v| v.id != var));
                    let ApChange::Known(shift) = changes.ap_change else {
                        panic!("unknown ap {i} -> {j}: {op}")
                    };
                    let target = StatementIdx(j).next(edge.target).0;
                    assert!(target > j, "cyclic propagation is outside this certificate");
                    pending.push((target, var, cell, delta + shift));
                }
            }
        }
        assert!(!uses.is_empty());

        uses
    }

    // A store may materialize an entire aggregate. Isolate the instruction
    // for this cell and account for the AP updates of its earlier siblings.
    fn store(&self, j: usize, delta: usize, cell: usize, temp: bool) -> Value {
        let c = self.invocation(j);
        let changes = &c.result_branch_changes[0];
        let expr = &c.ref_values[usize::from(!temp)].expression.cells;
        let actual = expr[cell].to_string();
        let casm = self.casm;
        let info = self.info;
        let [stored] = changes.refs.as_slice() else {
            panic!()
        };
        assert_eq!(stored.expression.cells.len(), expr.len());
        let dst = if temp {
            "[ap + 0]".to_owned()
        } else {
            c.ref_values[0].expression.cells[cell].to_string()
        };
        assert_eq!(
            changes.ap_change,
            ApChange::Known(if temp { expr.len() } else { 0 })
        );
        let post = &stored.expression.cells[cell];
        if temp {
            assert_eq!(post.to_string(), format!("[ap + -{}]", expr.len() - cell));
        } else {
            assert_eq!(post.to_string(), dst);
            assert!(dst.starts_with("[fp + "));
        }
        let mut pc = info[j].start_offset;
        let mut store = None;
        for l in 0..expr.len() {
            // Immediate flag occupies bit 50 of the instruction.
            let flags = &casm.bytecode[pc].value;
            assert_eq!(flags.bit(59), temp);
            assert!(!flags.bit(58));
            let width = 1 + usize::from(casm.bytecode[pc].value.bit(50));
            if l == cell {
                let words: Vec<_> = casm.bytecode[pc..pc + width]
                    .iter()
                    .map(|w| w.value.to_string())
                    .collect();
                store = Some(json!([
                    j,
                    delta,
                    actual,
                    pc,
                    dst,
                    if temp { cell } else { 0 },
                    words
                ]));
            }
            pc += width;
        }
        assert_eq!(pc, info[j].end_offset);
        assert!(
            !casm
                .hints
                .iter()
                .any(|(pc, _)| (info[j].start_offset..info[j].end_offset).contains(pc))
        );

        store.expect("missing store instruction")
    }
}
