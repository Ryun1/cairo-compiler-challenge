//! Gas-checked Sierra to CASM using the same public API as sierra-compile.
//! Emit the complete text, pre-serialization instruction words and hint record.
use cairo_lang_sierra::ProgramParser;
use cairo_lang_sierra_to_casm::compiler::{SierraToCasmConfig, compile};
use cairo_lang_sierra_to_casm::metadata::calc_metadata;
use cairo_lang_sierra_type_size::ProgramRegistryInfo;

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
    println!("{:?}", assembled.bytecode);
    println!("{:?}", assembled.hints);
    print!("{code}");
}
