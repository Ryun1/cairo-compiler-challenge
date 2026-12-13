// Compare full replacement and exact validation in the same release binary.
use cairo_lang_compiler::db::RootDatabase;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::db::files_group_input;
use cairo_lang_filesystem::ids::FileInput;
use cairo_lang_utils::ordered_hash_map::OrderedHashMap;
use salsa::{Durability, Setter};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Instant;
mod common;

type Snapshot = OrderedHashMap<FileInput, Arc<str>>;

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

use cairo_lang_test_plugin::{TestsCompilationConfig, compile_test_prepared_db};

fn main() {
    let config = common::bench_configs()
        .into_iter()
        .find(|c| c.name == "cairo_level_tests")
        .unwrap();
    let args: Vec<_> = std::env::args().collect();
    let arm = args[1].as_str();
    let helper = args[2] == "dependency";
    let output = Path::new(&args[3]);
    let mut db = common::build_db(&config, true);
    let mut inputs = setup_project(&mut db, &config.path).unwrap();
    let file = |name: &str| FileInput::OnDisk(config.path.join(name));
    let active = file("contracts/hello_starknet.cairo");
    let dep = file("utils.cairo");
    for i in 0..=12 {
        if arm == "fresh" && i > 0 {
            db = common::build_db(&config, true);
            inputs = setup_project(&mut db, &config.path).unwrap();
        }
        let price = 300 + i;
        let addition = if helper {
            String::from("crate::utils::pricing()")
        } else {
            price.to_string()
        };
        let start = Instant::now();
        let mut snapshot = scan(&config.path);
        assert_eq!(snapshot.len(), 215);
        let expr = "self.balance.read() + amount";
        assert!(snapshot[&active].contains(expr));
        let edit = snapshot[&active].replace(expr, &format!("{expr} + {addition}"));
        snapshot.insert(active.clone(), edit.into());
        if helper {
            let new_dep = format!(
                "{}\npub fn pricing() -> usize {{ {price} }}\n",
                snapshot[&dep]
            );
            snapshot.insert(dep.clone(), new_dep.into());
        }
        submit(&mut db, snapshot, arm == "B");
        let submitted = start.elapsed().as_nanos();
        let compiled = compile_test_prepared_db(
            &db,
            TestsCompilationConfig {
                starknet: true,
                contract_declarations: None,
                contract_crate_ids: None,
                executable_crate_ids: None,
                add_statements_functions: false,
                add_statements_code_locations: false,
                add_functions_debug_info: false,
                add_type_names: false,
                replace_ids: true,
            },
            inputs.clone(),
            DiagnosticsReporter::stderr().with_crates(&inputs),
        )
        .unwrap();
        let elapsed = start.elapsed().as_nanos();
        let program = compiled.sierra_program.program.to_string();
        std::fs::write(output.join(format!("{i}.sierra")), program).unwrap();
        println!("{submitted} {elapsed}");
    }
}
