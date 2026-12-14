//! Visit each concrete syntax node and check identities against an independent
//! prefix count using the original linear scan. The meter covers traversal only.
use std::time::Instant;

use cairo_lang_parser::utils::SimpleParserDatabase;
use cairo_lang_syntax::node::SyntaxNodeId;
use cairo_lang_syntax::node::key_fields::key_fields_range;
use sha2::{Digest, Sha256};

fn main() {
    for path in std::env::args().skip(1) {
        let text = std::fs::read_to_string(&path).unwrap();
        let db = SimpleParserDatabase::default();
        let file = db.parse_virtual(&text).unwrap();
        let start = Instant::now();
        let nodes = file.descendants(&db).collect::<Vec<_>>();
        let _ns = start.elapsed().as_nanos();

        let mut hash = Sha256::new();
        hash.update(text.as_bytes());
        let mut nonempty = 0;
        let mut wide = 0;
        let mut max_keys = 0;
        let mut edges = 0;
        for node in &nodes {
            let mut counts = Vec::new();
            let mut offset = node.offset(&db);
            let children = node.get_children(&db);
            hash.update(children.len().to_be_bytes());
            for child in children {
                let SyntaxNodeId::Child { parent, kind, index, key_fields } = child.raw_id(&db)
                else {
                    panic!("Expected a child node");
                };
                let green = child.green_node(&db);
                let key = (green.kind, &green.children()[key_fields_range(green.kind)]);
                let expected = if let Some((_, count)) = counts.iter_mut().find(|(k, _)| *k == key)
                {
                    let old = *count;
                    *count += 1;
                    old
                } else {
                    counts.push((key, 1usize));
                    0
                };
                assert_eq!(*parent, *node);
                assert_eq!((*kind, key_fields.as_ref()), key);
                assert_eq!(*index, expected);
                assert_eq!(child.offset(&db), offset);
                hash.update((*kind as u32).to_be_bytes());
                hash.update(index.to_be_bytes());
                hash.update(offset.as_u32().to_be_bytes());
                offset = offset.add_width(green.width(&db));
                edges += 1;
            }
            nonempty += usize::from(!counts.is_empty());
            wide += usize::from(counts.len() > 8);
            max_keys = max_keys.max(counts.len());
        }
        assert_eq!(edges + 1, nodes.len());
        let digest: String = hash.finalize().iter().map(|x| format!("{x:02x}")).collect();
        eprintln!("{edges} {nonempty} {wide} {max_keys} {digest}");
    }
}
