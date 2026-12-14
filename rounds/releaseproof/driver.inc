    let signatures: Vec<_> = program
        .funcs
        .iter()
        .map(|f| {
            let params: Vec<_> = f.signature.param_types.iter().map(|t| t.id).collect();
            let returns: Vec<_> = f.signature.ret_types.iter().map(|t| t.id).collect();
            (f.id.id, params, returns)
        })
        .collect();
    let layouts: Vec<_> = program
        .type_declarations
        .iter()
        .map(|t| {
            let args: Vec<_> = t.long_id.generic_args.iter().filter_map(|a| {
                if let GenericArg::Type(id) = a {
                    Some(id.id)
                } else {
                    None
                }
            }).collect();
            (t.id.id, t.long_id.generic_id.0.as_str(), args, t.long_id.to_string())
        })
        .collect();
