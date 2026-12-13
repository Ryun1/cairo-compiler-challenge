// Compare ordinary disk-backed operation with explicit managed source snapshots.
use std::path::Path;
use std::time::Instant;
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::db::{files_group_input, set_file_override};
use cairo_lang_filesystem::ids::{CrateInput, FileInput};
use salsa::{Durability, Setter};
mod common;

fn edit(db: &mut RootDatabase, path: &Path, contents: Option<String>) {
    set_file_override(db, FileInput::OnDisk(path.to_owned()), contents.map(Into::into));
}

fn diagnostics(db: &RootDatabase, inputs: &[CrateInput]) -> String {
    let mut text = String::new();
    DiagnosticsReporter::write_to_string(&mut text).with_crates(inputs).allow_warnings().check(db);
    text
}

fn sources(path: &Path, out: &mut Vec<std::path::PathBuf>) {
    for entry in std::fs::read_dir(path).unwrap() {
        let entry = entry.unwrap();
        if entry.file_type().unwrap().is_dir() {
            sources(&entry.path(), out);
        } else if entry.path().extension().is_some_and(|ext| ext == "cairo") {
            out.push(entry.path());
        }
    }
}

fn main() {
    let config = common::bench_configs().into_iter().find(|c| c.name == "cairo_level_tests").unwrap();
    let mut db = common::build_db(&config, true);
    let inputs = setup_project(&mut db, &config.path).unwrap();
    let original = diagnostics(&db, &inputs);
    if std::env::args().nth(1).as_deref() == Some("managed") {
        let mut files = vec![];
        sources(Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap().join("corelib/src").as_path(), &mut files);
        sources(&config.path, &mut files);
        files.sort();
        let group = files_group_input(&db);
        let mut map = group.file_overrides(&db).clone().unwrap();
        for path in files {
            let text = std::fs::read_to_string(&path).unwrap();
            map.insert(FileInput::OnDisk(path), text.into());
        }
        group.set_file_overrides(&mut db).with_durability(Durability::MEDIUM).to(Some(map));
        assert_eq!(diagnostics(&db, &inputs), original);
    }
    for name in ["contracts/hello_starknet.cairo", "utils.cairo"] {
        let path = config.path.join(name);
        let text = std::fs::read_to_string(&path).unwrap();
        edit(&mut db, &path, Some(format!("{text}\n// warmup\n")));
        assert_eq!(diagnostics(&db, &inputs), original);
        let mut samples = Vec::new();
        for n in 0..32 {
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
