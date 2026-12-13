use cairo_lang_compiler::diagnostics::DiagnosticsReporter;
use cairo_lang_compiler::project::setup_project;
use cairo_lang_filesystem::db::files_group_input;
use cairo_lang_filesystem::ids::FileInput;
use cairo_lang_utils::ordered_hash_map::OrderedHashMap;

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

use cairo_lang_compiler::CompilerConfig;
use cairo_lang_filesystem::db::FilesGroup;
use cairo_lang_filesystem::ids::CrateInput;
use cairo_lang_starknet::compile::compile_contract_in_prepared_db;
use cairo_lang_starknet_classes::casm_contract_class::CasmContractClass;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let mode = &args[1];
    let steps: usize = args[2].parse().unwrap();
    let offset: usize = args[3].parse().unwrap();
    let config = common::bench_configs()
        .into_iter()
        .find(|c| c.name == "cairo_level_tests")
        .unwrap();
    let mut db = common::build_db(&config, true);
    let mut inputs = setup_project(&mut db, &config.path).unwrap();
    let file = |name: &str| FileInput::OnDisk(config.path.join(name));
    let active = file("contracts/hello_starknet.cairo");
    let dep = file("utils.cairo");
    let baseline = scan(&config.path);
    let padding = mode == "bulk";
    let mut base = baseline.clone();
    if padding {
        for i in 0..1800 {
            base.insert(
                file(&format!("overlays/source_{i}.cairo")),
                format!("const C: u64 = {i};").into(),
            );
        }
    }
    for i in 0..steps {
        if mode == "fresh" && i > 0 {
            db = common::build_db(&config, true);
            inputs = setup_project(&mut db, &config.path).unwrap();
        }
        let mut state = base.clone();
        let phase = i % 12;
        let seed = offset + i / 12;
        let expression = "self.balance.read() + amount";
        let change = match phase {
            0 | 11 => expression.to_owned(),
            1 | 2 | 3 => format!("{expression} + {}", 1000 + seed),
            4..=8 => format!("{expression} + crate::utils::pricing()"),
            9 | 10 => format!("{expression} + {}", 1001 + seed),
            _ => unreachable!(),
        };
        assert_eq!(state[&active].matches(expression).count(), 1);
        state.insert(
            active.clone(),
            base[&active].replace(expression, &change).into(),
        );
        if matches!(phase, 4..=8) {
            let value = match phase {
                4 => 2000 + seed,
                5..=7 => 2001 + seed,
                _ => 2002 + seed,
            };
            state.insert(
                dep.clone(),
                format!("{}\npub fn pricing() -> usize {{ {value} }}\n", base[&dep]).into(),
            );
        }
        if matches!(phase, 2 | 3 | 4 | 6 | 7 | 8 | 10) {
            state.insert(
                file(&format!("overlay_{seed}.cairo")),
                Arc::from("// open buffer"),
            );
        }
        if matches!(phase, 3 | 4 | 7 | 8 | 9) {
            state = state.into_iter().rev().collect();
        }
        let group = files_group_input(&db);
        let original = state.clone();
        let now = Instant::now();
        group.refresh_file_overrides(&mut db, state);
        let submit = now.elapsed().as_nanos();
        let mut artifact = None;
        let mut class = 0;
        if !padding {
            let ids = CrateInput::into_crate_ids(&db, inputs.clone());
            let compiler = CompilerConfig {
                diagnostics_reporter: DiagnosticsReporter::default()
                    .with_crates(&inputs)
                    .allow_warnings(),
                replace_ids: true,
                ..Default::default()
            };
            let output = compile_contract_in_prepared_db(
                &db,
                Some("cairo_level_tests::contracts::hello_starknet::hello_starknet"),
                ids,
                compiler,
            )
            .unwrap();
            class = now.elapsed().as_nanos();
            let raw = output.extract_sierra_program(false).unwrap();
            let casm =
                CasmContractClass::from_contract_class(output.clone(), raw, true, usize::MAX)
                    .unwrap();
            artifact = Some((output, casm));
        }
        let total = now.elapsed().as_nanos();
        let view = group.file_overrides(&db).as_ref().unwrap();
        assert_eq!(view, &original);
        assert_eq!(db.file_overrides().len(), view.len());
        let row = serde_json::json!([i, phase, submit, class, total, view.len(), artifact]);
        println!("{row}");
    }
}
