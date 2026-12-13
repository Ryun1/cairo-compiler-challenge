// Independent diagnostic timing. Reuse the exact project's test/plugin configuration.
use std::path::Path;
use std::time::Instant;

use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::db::FilesGroup;
use cairo_lang_filesystem::ids::{CrateInput, FileLongId};
use cairo_lang_filesystem::override_file_content;
use cairo_lang_utils::Intern;

mod common;

fn edit(db: &mut RootDatabase, path: &Path, contents: Option<String>) {
    let file = FileLongId::OnDisk(path.to_owned()).intern(db);
    override_file_content!(db, file, contents.map(Into::into));
}

fn diagnostics(db: &RootDatabase, inputs: &[CrateInput]) -> String {
    let mut text = String::new();
    DiagnosticsReporter::write_to_string(&mut text).with_crates(inputs).allow_warnings().check(db);
    text
}

fn main() {
    let config = common::bench_configs().into_iter().find(|c| c.name == "cairo_level_tests").unwrap();
    let mut db = common::build_db(&config, true);
    let inputs = setup_project(&mut db, &config.path).unwrap();
    let original = diagnostics(&db, &inputs);
    for name in ["contracts/hello_starknet.cairo", "utils.cairo"] {
        let path = config.path.join(name);
        let text = std::fs::read_to_string(&path).unwrap();
        edit(&mut db, &path, Some(format!("{text}\n// warmup\n")));
        assert_eq!(diagnostics(&db, &inputs), original);
        let mut samples = Vec::new();
        for n in 0..64 {
            let change = format!("{text}\n// edit {n}\n");
            let start = Instant::now();
            edit(&mut db, &path, Some(change));
            let report = diagnostics(&db, &inputs);
            samples.push(start.elapsed().as_nanos());
            assert_eq!(report, original);
        }
        println!("{name} {samples:?}");
        let error = format!("{text}\nfn broken() -> u32 {{ missing_symbol }}\n");
        edit(&mut db, &path, Some(error.clone()));
        let observed = diagnostics(&db, &inputs);
        assert!(observed.contains("missing_symbol"));
        let mut fresh = common::build_db(&config, true);
        let fresh_inputs = setup_project(&mut fresh, &config.path).unwrap();
        edit(&mut fresh, &path, Some(error));
        assert_eq!(observed, diagnostics(&fresh, &fresh_inputs));
        edit(&mut db, &path, None);
        assert_eq!(diagnostics(&db, &inputs), original);
    }
}
