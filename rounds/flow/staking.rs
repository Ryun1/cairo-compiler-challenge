use cairo_lang_sierra_generator::canonical_id_replacer::CanonicalReplacer;
use cairo_lang_sierra_generator::replace_ids::SierraIdReplacer;
mod common;
fn main() {
    let config = common::BenchConfig {
        name: "staking",
        path: std::env::args_os().nth(1).unwrap().into(),
        starknet: true,
        sierra_phases: false,
        main_crate: Some("staking"),
    };
    let start = std::time::Instant::now();
    let program = common::run_cairo_to_sierra(&config);
    eprintln!(
        "result {} {} {}",
        start.elapsed().as_nanos(),
        program.funcs.len(),
        program.statements.len()
    );
    let out = std::path::PathBuf::from(std::env::args_os().nth(2).unwrap());
    std::fs::write(out.join("original.sierra"), format!("{program}\n")).unwrap();
    let canonical = CanonicalReplacer::from_program(&program).apply(&program);
    std::fs::write(out.join("program.sierra"), format!("{canonical}\n")).unwrap();
}
