//! Emit the assembled words from the very same Sierra program printed
//! by the release compiler. The independent encoder lives in Lean.
use cairo_lang_sierra::ProgramParser;
use cairo_lang_sierra_to_casm::compiler::{SierraToCasmConfig, compile};
use cairo_lang_sierra_to_casm::metadata::calc_metadata;
use cairo_lang_sierra_type_size::ProgramRegistryInfo;

fn main() {
    let path = std::env::args().nth(1).unwrap();
    let source = std::fs::read_to_string(path).unwrap();
    let sierra = ProgramParser::new().parse(&source).unwrap();
    let registry = ProgramRegistryInfo::new(&sierra).unwrap();
    let metadata = calc_metadata(&sierra, &registry, Default::default()).unwrap();
    let config = SierraToCasmConfig { gas_usage_check: true, max_bytecode_size: usize::MAX };
    let program = compile(&sierra, &registry, &metadata, config).unwrap();
    let assembly = program.assemble();
    let words = assembly.bytecode.iter().map(ToString::to_string).collect::<Vec<_>>();
    let hints = assembly.hints.iter().map(|(pc, v)| (*pc, v.len())).collect::<Vec<_>>();
    let data = serde_json::json!({"words": words, "hints": hints, "casm": program.to_string()});
    println!("{data}");
}
