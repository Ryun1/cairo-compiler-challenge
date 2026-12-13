// Compare full replacement and exact validation in the same release binary.
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::db::files_group_input;
use cairo_lang_filesystem::ids::{CrateInput, FileInput};
use cairo_lang_utils::ordered_hash_map::OrderedHashMap;
use salsa::{Durability, Setter};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Instant;
mod common;

type Snapshot = OrderedHashMap<FileInput, Arc<str>>;

fn diagnostics(db: &RootDatabase, inputs: &[CrateInput]) -> String {
    let mut text = String::new();
    DiagnosticsReporter::write_to_string(&mut text)
        .with_crates(inputs)
        .allow_warnings()
        .check(db);
    text
}

fn sources(path: &Path, out: &mut Vec<PathBuf>) {
    for entry in std::fs::read_dir(path).unwrap() {
        let entry = entry.unwrap();
        if entry.file_type().unwrap().is_dir() {
            sources(&entry.path(), out);
        } else if entry.path().extension().is_some_and(|ext| ext == "cairo") {
            out.push(entry.path());
        }
    }
}

fn scan(root: &Path) -> Snapshot {
    let mut files = vec![];
    sources(
        &Path::new(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .unwrap()
            .join("corelib/src"),
        &mut files,
    );
    sources(root, &mut files);
    files.sort();
    files
        .into_iter()
        .map(|path| {
            let text = std::fs::read_to_string(&path).unwrap();
            (FileInput::OnDisk(path), text.into())
        })
        .collect()
}

fn submit(db: &mut RootDatabase, snapshot: Snapshot, validate: bool) {
    let group = files_group_input(db);
    if validate {
        group.refresh_file_overrides(db, snapshot);
    } else {
        group
            .set_file_overrides(db)
            .with_durability(Durability::MEDIUM)
            .to(Some(snapshot));
    }
}

fn main() {
    let config = common::bench_configs()
        .into_iter()
        .find(|c| c.name == "cairo_level_tests")
        .unwrap();
    let mut db = common::build_db(&config, true);
    let inputs = setup_project(&mut db, &config.path).unwrap();
    let validate = std::env::args().nth(1).unwrap() == "B";
    let disk = std::env::args().nth(2).unwrap() == "disk";
    let snapshot = scan(&config.path);
    let file = |name: &str| FileInput::OnDisk(config.path.join(name));
    let active = file("contracts/hello_starknet.cairo");
    let dep = file("utils.cairo");
    let source = &snapshot[&active];
    assert!(source.contains("self.balance.read() + amount"));
    submit(&mut db, snapshot.clone(), validate);
    let original = diagnostics(&db, &inputs);
    let mut timings = vec![];
    let mut input_times = vec![];
    for i in 0..33 {
        let change = source.replace(
            "self.balance.read() + amount",
            &format!("self.balance.read() + amount + {i}"),
        );
        let start = Instant::now();
        let mut updated = if disk {
            scan(&config.path)
        } else {
            snapshot.clone()
        };
        updated.insert(active.clone(), change.into());
        submit(&mut db, updated, validate);
        let submission = start.elapsed().as_nanos();
        let report = diagnostics(&db, &inputs);
        let elapsed = start.elapsed().as_nanos();
        assert_eq!(report, original);
        if i > 0 {
            timings.push(elapsed);
            input_times.push(submission);
        }
    }
    // Change only a dependency of the edited contract. Compare the precise
    // diagnostics with a fresh database using the bulk replacement interface.
    let check = |db: &mut RootDatabase, files: Snapshot, expect: &str| {
        submit(db, files.clone(), validate);
        let observed = diagnostics(db, &inputs);
        let mut fresh = common::build_db(&config, true);
        let fresh_inputs = setup_project(&mut fresh, &config.path).unwrap();
        submit(&mut fresh, files, false);
        assert_eq!(observed, diagnostics(&fresh, &fresh_inputs));
        if expect.is_empty() {
            assert_eq!(observed, original);
        } else {
            assert!(observed.contains(expect), "{observed}");
        }
    };
    let mut modified = snapshot.clone();
    modified.insert(
        active,
        source
            .replace(" + amount", " + amount + crate::utils::pricing()")
            .into(),
    );
    for function in ["pricing", "pricinx", "pricing"] {
        modified.insert(
            dep.clone(),
            format!(
                "{}\npub fn {function}() -> usize {{ 12 }}\n",
                snapshot[&dep]
            )
            .into(),
        );
        check(
            &mut db,
            modified.clone(),
            if function == "pricing" { "" } else { "pricing" },
        );
    }
    let root = file("lib.cairo");
    let mut extra = snapshot.clone();
    extra.insert(
        root.clone(),
        format!("{}\nmod flow_dep;\n", snapshot[&root]).into(),
    );
    check(&mut db, extra.clone(), "flow_dep");
    extra.insert(file("flow_dep.cairo"), "".into());
    check(&mut db, extra, "");
    check(&mut db, snapshot.clone(), "");
    println!(
        "{{\"files\":{},\"submission_ns\":{input_times:?},\"diagnostics_inclusive_ns\":{timings:?}}}",
        snapshot.len()
    );
}
