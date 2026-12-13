mod common;
use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_compiler::{CompilerConfig, compile_prepared_db_program};
use cairo_lang_filesystem::db::files_group_input;
use cairo_lang_filesystem::ids::{CrateInput, FileInput};
use cairo_lang_sierra_generator::canonical_id_replacer::CanonicalReplacer;
use cairo_lang_sierra_generator::replace_ids::SierraIdReplacer;
use cairo_lang_utils::ordered_hash_map::OrderedHashMap;
use salsa::{Durability, Setter};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Instant;

fn gather(dir: &Path, files: &mut Vec<PathBuf>) {
    for entry in std::fs::read_dir(dir).unwrap() {
        let e = entry.unwrap();
        if e.file_type().unwrap().is_dir() {
            gather(&e.path(), files);
        } else if e.path().extension().is_some_and(|x| x == "cairo") {
            files.push(e.path());
        }
    }
}

fn main() {
    let args: Vec<_> = std::env::args_os().collect();
    let root = PathBuf::from(&args[1]);
    let output = PathBuf::from(&args[2]);
    let config = common::BenchConfig {
        name: "staking",
        path: root.clone(),
        starknet: true,
        sierra_phases: false,
        main_crate: Some("staking"),
    };
    let mut roots = vec![
        Path::new(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .unwrap()
            .join("corelib/src"),
    ];
    for line in std::fs::read_to_string(root.join("cairo_project.toml"))
        .unwrap()
        .lines()
        .skip(1)
    {
        if line.starts_with('[') {
            break;
        }
        if let Some((_, path)) = line.split_once(" = ") {
            roots.push(PathBuf::from(path.trim_matches('"')));
        }
    }
    assert_eq!(roots.len(), 15);
    let active = FileInput::OnDisk(
        root.join("staking/workspace/apps/staking/contracts/src/constants.cairo"),
    );
    let build = || {
        let mut db = common::build_db(&config, false);
        let mut inputs = setup_project(&mut db, &root).unwrap();
        inputs.retain(|i| matches!(i,CrateInput::Real { name, .. } if name=="staking"));
        assert_eq!(inputs.len(), 1);
        (db, inputs)
    };
    let (mut db, mut inputs) = build();
    for i in 0..=12 {
        if args[3] == "fresh" && i > 0 {
            (db, inputs) = build();
        }
        let start = Instant::now();
        let mut files = vec![];
        for dir in &roots {
            gather(dir, &mut files);
        }
        files.sort();
        let mut snapshot: OrderedHashMap<FileInput, Arc<str>> = files
            .into_iter()
            .map(|path| {
                let text = std::fs::read_to_string(&path).unwrap();
                (FileInput::OnDisk(path), text.into())
            })
            .collect();
        let count = snapshot.len();
        let target = "const ALPHA: u128 = 25;";
        assert_eq!(snapshot[&active].matches(target).count(), 1);
        let text = snapshot[&active].replace(target, &format!("const ALPHA: u128 = {};", 25 + i));
        snapshot.insert(active.clone(), text.into());
        let group = files_group_input(&db);
        if args[3] == "B" {
            group.refresh_file_overrides(&mut db, snapshot);
        } else {
            group
                .set_file_overrides(&mut db)
                .with_durability(Durability::MEDIUM)
                .to(Some(snapshot));
        }
        let submission = start.elapsed().as_nanos();
        let diagnostics_reporter = DiagnosticsReporter::ignoring()
            .with_crates(&inputs)
            .allow_warnings();
        let ids = CrateInput::into_crate_ids(&db, inputs.clone());
        let program = compile_prepared_db_program(
            &db,
            ids,
            CompilerConfig {
                diagnostics_reporter,
                ..Default::default()
            },
        )
        .unwrap();
        let elapsed = start.elapsed().as_nanos();
        let canonical = CanonicalReplacer::from_program(&program).apply(&program);
        std::fs::write(output.join(format!("{i}.sierra")), format!("{canonical}\n")).unwrap();
        println!("{count} {submission} {elapsed}");
    }
}
