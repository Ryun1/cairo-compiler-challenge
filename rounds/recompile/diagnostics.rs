// The replay driver prepends the client's common module, imports and scan() helper.
use cairo_lang_filesystem::db::set_file_override;

fn main() {
    let args: Vec<_> = std::env::args().collect();
    let fresh = args[1] == "fresh";
    let rounds = args[2].parse::<usize>().unwrap();
    let config = common::bench_configs()
        .into_iter()
        .find(|c| c.name == "cairo_level_tests")
        .unwrap();
    let mut db = common::build_db(&config, true);
    let mut inputs = setup_project(&mut db, &config.path).unwrap();
    let file = |name: &str| FileInput::OnDisk(config.path.join(name));
    let active = file("contracts/hello_starknet.cairo");
    let dep = file("utils.cairo");
    let extra = file("auxiliary_unused.cairo");
    let original = scan(&config.path);
    let mut state = original.clone();
    let expr = "self.balance.read() + amount";
    let update = |s: &str| -> Arc<str> { original[&active].replace(expr, s).into() };
    let price = |s: &str| -> Arc<str> {
        format!("{}\npub fn pricing() -> usize {{ {s} }}\n", original[&dep]).into()
    };
    for i in 0..rounds * 20 {
        let phase = i % 20;
        let number = (311 + i / 20).to_string();
        let edit = match phase {
            0 | 19 => {
                state = original.clone();
                None
            }
            1 => Some((&active, Some(update("missing_value")))),
            2 => Some((&extra, Some(Arc::from("fn unused(")))),
            3 | 8 | 13 | 17 => {
                state = state.into_iter().rev().collect();
                None
            }
            4 => Some((
                &active,
                Some(update("self.balance.read() + crate::utils::pricing()")),
            )),
            5 | 10 | 14 => Some((&dep, Some(price(&number)))),
            6 => Some((&dep, Some(price("false")))),
            7 => Some((&extra, None)),
            9 => Some((&dep, Some(price("1 + ")))),
            11 => Some((&dep, None)),
            12 => Some((&dep, Some(price("unresolved_symbol")))),
            15 => Some((&active, None)),
            16 => Some((&active, Some(update("(amount + )")))),
            18 => Some((&active, Some(original[&active].clone()))),
            _ => unreachable!(),
        };
        if let Some((file, text)) = &edit {
            match text {
                Some(text) => {
                    state.insert((*file).clone(), text.clone());
                }
                None => {
                    state.swap_remove(*file).unwrap();
                }
            }
        }
        if fresh && i > 0 {
            db = common::build_db(&config, true);
            inputs = setup_project(&mut db, &config.path).unwrap();
        }
        let group = files_group_input(&db);
        if !fresh
            && (i / 20 + phase) % 3 == 0
            && let Some((file, text)) = edit
        {
            set_file_override(&mut db, file.clone(), text);
        } else {
            group.refresh_file_overrides(&mut db, state.clone());
        }
        let ids = CrateInput::into_crate_ids(&db, inputs.clone());
        let mut diag = String::new();
        let output = compile_contract_in_prepared_db(
            &db,
            Some("cairo_level_tests::contracts::hello_starknet::hello_starknet"),
            ids,
            CompilerConfig {
                diagnostics_reporter: DiagnosticsReporter::write_to_string(&mut diag)
                    .with_crates(&inputs)
                    .allow_warnings(),
                replace_ids: true,
                ..Default::default()
            },
        );
        let artifact = output.ok().map(|out| {
            let raw = out.extract_sierra_program(false).unwrap();
            let casm =
                CasmContractClass::from_contract_class(out.clone(), raw, true, usize::MAX).unwrap();
            (out, casm)
        });
        assert_eq!(
            artifact.is_some(),
            matches!(phase, 0 | 5 | 10 | 14 | 15 | 18 | 19),
            "{i} {diag}"
        );
        let view = group.file_overrides(&db).as_ref().unwrap();
        assert!(view.iter().eq(state.iter()));
        assert_eq!(db.file_overrides().len(), view.len());
        println!("{}", serde_json::json!([i, view.len(), diag, artifact]));
    }
}
