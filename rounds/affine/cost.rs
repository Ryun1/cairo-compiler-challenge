// Price serialized programs independently of the optimizer's Salsa callback.
use cairo_lang_runnable_utils::cost::FunctionCost;
use cairo_lang_sierra::ProgramParser;
use serde_json::json;

fn main() {
    let parser = ProgramParser::new();
    for path in std::env::args().skip(1) {
        let program = parser
            .parse(&std::fs::read_to_string(path).unwrap())
            .unwrap();
        let n = program.statements.len();
        let cost = FunctionCost::measure(program).unwrap();
        let tokens = cost
            .tokens
            .iter()
            .map(|(t, v)| (t.name(), *v))
            .collect::<std::collections::BTreeMap<_, _>>();
        println!(
            "{}",
            json!({"tokens":tokens,"words":cost.words,"ap":cost.ap_change,"statements":n})
        );
    }
}
