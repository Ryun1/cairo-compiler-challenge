//! Build the canonical file root using the production parser. Visit the top-level
//! items, then validate their order, exact spans and ordinal independently.
use std::fmt::Write;
use std::time::Instant;

use cairo_lang_parser::utils::SimpleParserDatabase;
use cairo_lang_syntax::node::SyntaxNodeId;
use cairo_lang_syntax::node::kind::SyntaxKind;
use sha2::{Digest, Sha256};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let n = args[1].parse::<usize>().unwrap();
    let distinct = args[2].parse::<usize>().unwrap();
    let iterations = args[3].parse::<usize>().unwrap();
    assert!(distinct > 0 && distinct <= n);
    let mut text = String::new();
    let mut offsets = vec![0];
    for i in 0..n {
        writeln!(text, "fn method_{}() {{}}", i % distinct).unwrap();
        offsets.push(text.len());
    }
    let mut hash = Sha256::new();
    hash.update(text.as_bytes());
    let mut total = 0;
    let mut children = 0;
    for _ in 0..iterations {
        let start = Instant::now();
        let db = SimpleParserDatabase::default();
        let root = db.parse_virtual(&text).unwrap();
        let list = root.get_children(&db)[0];
        assert_eq!(list.kind(&db), SyntaxKind::ModuleItemList);
        let before = start.elapsed().as_nanos();
        let items = list.get_children(&db);
        let after = start.elapsed().as_nanos();
        total += after;
        children += after - before;

        assert_eq!(items.len(), n);
        for (i, item) in items.iter().enumerate() {
            let SyntaxNodeId::Child { parent, kind, index, key_fields } = item.raw_id(&db) else {
                panic!("Expected a child node");
            };
            assert_eq!(*parent, list);
            assert_eq!(*kind, SyntaxKind::FunctionWithBody);
            assert_eq!(*index, i / distinct);
            let fields = &item.green_node(&db).children()[2..3];
            assert_eq!(key_fields.as_ref(), fields);
            let span = item.span(&db);
            assert_eq!(span.start.as_u32() as usize, offsets[i]);
            assert_eq!(span.end.as_u32() as usize, offsets[i + 1]);
            hash.update(span.start.as_u32().to_be_bytes());
            hash.update(span.end.as_u32().to_be_bytes());
            hash.update(index.to_be_bytes());
        }
    }
    let digest: String = hash.finalize().iter().map(|x| format!("{x:02x}")).collect();
    println!("{total} {children} {digest}");
}
