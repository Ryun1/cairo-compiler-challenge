use cairo_lang_compiler::CompilerConfig;
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_starknet::compile::compile_contract_in_prepared_db;
use cairo_lang_starknet::starknet_plugin_suite;
use cairo_lang_starknet_classes::allowed_libfuncs::ListSelector;
use cairo_lang_starknet_classes::casm_contract_class::CasmContractClass;
use std::{env, fs, path::Path};

fn main() {
    let mut args = env::args().skip(1);
    let out = args.next().unwrap();
    let mut db = RootDatabase::builder()
        .detect_corelib()
        .with_default_plugin_suite(starknet_plugin_suite())
        .build()
        .unwrap();
    let inputs = setup_project(
        &mut db,
        Path::new("crates/cairo-lang-starknet/cairo_level_tests"),
    )
    .unwrap();
    for name in args {
        let config = CompilerConfig {
            diagnostics_reporter: DiagnosticsReporter::default()
                .with_crates(&inputs)
                .allow_warnings(),
            replace_ids: true,
            ..Default::default()
        };
        let path = format!("cairo_level_tests::contracts::{name}");
        let ids = CrateInput::into_crate_ids(&db, inputs.clone());
        let class = compile_contract_in_prepared_db(&db, Some(&path), ids, config).unwrap();
        let source = class.extract_sierra_program(true).unwrap();
        source
            .validate_version_compatible(ListSelector::ListName("all".into()))
            .unwrap();
        let stem = format!("{out}/{}", name.replace("::", "__"));
        fs::write(format!("{stem}.sierra"), source.program.to_string()).unwrap();
        fs::write(
            format!("{stem}.contract_class.json"),
            serde_json::to_string_pretty(&class).unwrap() + "\n",
        )
        .unwrap();
        let extracted = class.extract_sierra_program(false).unwrap();
        let casm =
            CasmContractClass::from_contract_class(class, extracted, true, usize::MAX).unwrap();
        fs::write(
            format!("{stem}.compiled_contract_class.json"),
            serde_json::to_string_pretty(&casm).unwrap() + "\n",
        )
        .unwrap();
        println!("{name} {:#x}", casm.compiled_class_hash());
    }
}
