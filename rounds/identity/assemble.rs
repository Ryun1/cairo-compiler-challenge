//! Read entry offsets and raw bytecode through the release Sierra backend.
use cairo_lang_sierra::ProgramParser;
use cairo_lang_sierra_to_casm::compiler::{SierraToCasmConfig, compile};
use cairo_lang_sierra_to_casm::metadata::{calc_metadata, calc_metadata_ap_change_only};
use cairo_lang_sierra_type_size::ProgramRegistryInfo;

fn main() {
    let source = std::fs::read_to_string(std::env::args().nth(1).unwrap()).unwrap();
    let program = ProgramParser::new().parse(&source).unwrap();
    let info = ProgramRegistryInfo::new(&program).unwrap();
    let metered = std::env::args().nth(2).unwrap() != "ungassed";
    let metadata = if metered {
        calc_metadata(&program, &info, Default::default()).unwrap()
    } else {
        calc_metadata_ap_change_only(&program, &info).unwrap()
    };
    let code = compile(
        &program,
        &info,
        &metadata,
        SierraToCasmConfig {
            gas_usage_check: metered,
            max_bytecode_size: usize::MAX,
        },
    )
    .unwrap();
    let entries: Vec<_> = program
        .funcs
        .iter()
        .map(|f| code.debug_info.sierra_statement_info[f.entry_point.0].start_offset)
        .collect();
    let assembled = code.assemble();
    println!("{entries:?}");
    println!("{:?}", assembled.bytecode);
    println!("{:?}", assembled.hints);
    print!("{code}");
}
