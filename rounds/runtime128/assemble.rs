//! Extract the actual binding of every u128_safe_divmod and trace both hints.
use cairo_lang_sierra::ProgramParser;
use cairo_lang_sierra::program::{BranchTarget, GenericArg, Statement};
use cairo_lang_sierra_to_casm::compiler::{SierraToCasmConfig, StatementKindDebugInfo, compile};
use cairo_lang_sierra_to_casm::invocations::ApTrackingChange;
use cairo_lang_sierra_to_casm::metadata::calc_metadata;
use cairo_lang_sierra_type_size::ProgramRegistryInfo;
use std::collections::BTreeMap;

fn main() {
    let source = std::fs::read_to_string(std::env::args().nth(1).unwrap()).unwrap();
    let program = ProgramParser::new().parse(&source).unwrap();
    let info = ProgramRegistryInfo::new(&program).unwrap();
    let metadata = calc_metadata(&program, &info, Default::default()).unwrap();
    let code = compile(
        &program,
        &info,
        &metadata,
        SierraToCasmConfig {
            gas_usage_check: true,
            max_bytecode_size: usize::MAX,
        },
    )
    .unwrap();
    let assembled = code.assemble();
    let names: BTreeMap<_, _> = program
        .type_declarations
        .iter()
        .map(|t| (t.id.id, &t.long_id))
        .collect();
    let libs: BTreeMap<_, _> = program
        .libfunc_declarations
        .iter()
        .map(|t| (t.id.id, &t.long_id))
        .collect();
    let debug = &code.debug_info.sierra_statement_info;
    assert_eq!(program.statements.len(), debug.len());
    for (i, stmt) in program.statements.iter().enumerate() {
        let Statement::Invocation(inv) = stmt else {
            continue;
        };
        if libs[&inv.libfunc_id.id].to_string() != "u128_safe_divmod" {
            continue;
        }
        let [branch] = inv.branches.as_slice() else {
            panic!()
        };
        assert_eq!(branch.target, BranchTarget::Fallthrough);
        let meta = &debug[i];
        let StatementKindDebugInfo::Invoke(call) = &meta.additional_kind_info else {
            panic!()
        };
        let [out] = call.result_branch_changes.as_slice() else {
            panic!()
        };
        assert_eq!(out.ap_tracking_change, ApTrackingChange::None);
        let [ptr, x, d] = call.ref_values.as_slice() else {
            panic!()
        };
        let [end, q, r] = out.refs.as_slice() else {
            panic!()
        };
        assert_eq!(names[&ptr.ty.id].to_string(), "RangeCheck");
        assert_eq!(names[&x.ty.id].to_string(), "u128");
        let nz = names[&d.ty.id];
        assert_eq!(nz.generic_id.0.as_str(), "NonZero");
        let [GenericArg::Type(ty)] = nz.generic_args.as_slice() else {
            panic!()
        };
        assert_eq!(&x.ty, ty);
        assert_eq!(ptr.ty, end.ty);
        assert_eq!(x.ty, q.ty);
        assert_eq!(x.ty, r.ty);
        let cells = [
            &ptr.expression,
            &x.expression,
            &d.expression,
            &end.expression,
            &q.expression,
            &r.expression,
        ]
        .map(|value| {
            let [cell] = value.cells.as_slice() else {
                panic!()
            };
            cell.to_string()
        });
        let span = meta.start_offset..meta.end_offset;
        let hints: Vec<_> = assembled
            .hints
            .iter()
            .filter(|(pc, _)| span.contains(pc))
            .collect();
        eprintln!(
            "{i}\t{}\t{}\t{:?}\t{:?}\t{:?}",
            span.start, span.end, out.ap_change, cells, hints
        );
    }
    println!("{:?}", assembled.bytecode);
    println!("{:?}", assembled.hints);
    print!("{code}");
}
