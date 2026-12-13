//! Release-only sidecar. The public prepared path is a differential
//! control. The uninstrumented CLI is timed separately.
use std::path::Path;
use std::time::Instant;

use cairo_lang_runner::SierraCasmRunner;
use cairo_lang_sierra_to_casm::metadata::MetadataComputationConfig;
use cairo_lang_test_plugin::TestsCompilationConfig;
use cairo_lang_test_runner::TestCompiler;
use sha2::{Digest, Sha256};

fn main() {
    let audit = std::env::args().nth(1).unwrap() == "audit";
    let source = std::env::args().nth(2).unwrap();
    let config = TestsCompilationConfig {
        starknet: true,
        add_statements_functions: false,
        add_statements_code_locations: false,
        contract_declarations: None,
        contract_crate_ids: None,
        executable_crate_ids: None,
        add_functions_debug_info: false,
        add_type_names: false,
        replace_ids: false,
    };
    let compiler = TestCompiler::try_new(Path::new(&source), false, true, config).unwrap();
    let compiled = compiler.build().unwrap();
    let tests = compiled.metadata.named_tests;
    let runner = SierraCasmRunner::new(
        compiled.sierra_program.program,
        Some(MetadataComputationConfig {
            function_set_costs: compiled.metadata.function_set_costs,
            ..Default::default()
        }),
        compiled.metadata.contracts_info,
        audit.then(Default::default),
    )
    .unwrap();
    assert_eq!(tests.len(), 87);
    for (name, test) in tests {
        assert!(!test.ignored);
        let func = runner.find_function_by_name(&name).unwrap();
        let start = Instant::now();
        let result = runner
            .run_function_with_starknet_context(
                func,
                vec![],
                test.available_gas,
                Default::default(),
            )
            .unwrap();
        let ns = start.elapsed().as_nanos();
        let digest = if audit {
            let (mut processor, context) = runner
                .prepare_starknet_context(func, vec![], test.available_gas, Default::default())
                .unwrap();
            let reference = runner
                .run_function_with_prepared_starknet_context(func, &mut processor, context)
                .unwrap();
            assert_eq!(result.gas_counter, reference.gas_counter);
            assert_eq!(result.memory, reference.memory);
            assert_eq!(result.value, reference.value);
            assert_eq!(
                result.used_resources.basic_resources,
                reference.used_resources.basic_resources
            );
            assert_eq!(
                result.used_resources.syscalls,
                reference.used_resources.syscalls
            );
            assert_eq!(result.profiling_info, reference.profiling_info);
            assert!(result.profiling_info.is_some());
            let mut hash = Sha256::new();
            for cell in &result.memory {
                match cell {
                    Some(value) => {
                        hash.update([1]);
                        hash.update(value.to_bytes_be());
                    }
                    None => hash.update([0]),
                }
            }
            hash.finalize()
                .iter()
                .map(|b| format!("{b:02x}"))
                .collect::<String>()
        } else {
            String::new()
        };
        let detail = (
            name,
            format!("{:?}", result.gas_counter),
            format!("{:?}", result.value),
            result.used_resources.basic_resources.n_steps,
            result.used_resources.basic_resources.n_memory_holes,
            result.memory.len(),
            digest,
            ns,
        );
        eprintln!("receipt {}", serde_json::to_string(&detail).unwrap());
    }
}
