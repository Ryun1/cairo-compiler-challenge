//! Collect statement boundaries, concrete types and resolved references.
use cairo_lang_sierra::ProgramParser;
use cairo_lang_sierra_to_casm::compiler::{SierraToCasmConfig, StatementKindDebugInfo, compile};
use cairo_lang_sierra_to_casm::metadata::calc_metadata;
use cairo_lang_sierra_type_size::ProgramRegistryInfo;

macro_rules! refs {
    ($values:expr) => {{
        let mut encoded = vec![];
        for value in $values {
            let cells: Vec<_> = value
                .expression
                .cells
                .iter()
                .map(ToString::to_string)
                .collect();
            encoded.push(format!("[{},{cells:?}]", value.ty.id));
        }
        format!("[{}]", encoded.join(","))
    }};
}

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
    let debug = &code.debug_info.sierra_statement_info;
    assert_eq!(debug.len(), program.statements.len());
    for ty in &program.type_declarations {
        if let Some(size) = info.type_sizes.get(&ty.id) {
            eprintln!("type {} {size}", ty.id.id);
        }
    }
    for (i, row) in debug.iter().enumerate() {
        let (input, output) = match &row.additional_kind_info {
            StatementKindDebugInfo::Invoke(call) => {
                let outs = call
                    .result_branch_changes
                    .iter()
                    .map(|ch| refs!(&ch.refs))
                    .collect::<Vec<_>>()
                    .join(",");
                (refs!(&call.ref_values), outs)
            }
            StatementKindDebugInfo::Return(ret) => (refs!(&ret.ref_values), String::new()),
        };
        let start = row.start_offset;
        let end = row.end_offset;
        eprintln!("[{i},{start},{end},{input},[{output}]]");
    }
    let asm = code.assemble();
    println!("{:?}", asm.bytecode);
    println!("{:?}", asm.hints);
    print!("{code}");
}
