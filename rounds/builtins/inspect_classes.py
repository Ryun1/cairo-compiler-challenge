"""Join external entry point builtins to ABI names using the compiler's selector function."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"flow"))
import classes
import link
from measure import ENV, WORK, revision, digest

EXTRA = """
    let mut names = std::collections::BTreeMap::new();
    fn collect(item: &serde_json::Value, names: &mut std::collections::BTreeMap<String, String>) {
        if item["type"] == "function" {
            let name = item["name"].as_str().unwrap();
            let selector = cairo_lang_starknet_classes::keccak::starknet_keccak(name.as_bytes());
            let key = format!("{selector:#x}");
            assert!(names.insert(key,name.to_string()).is_none());
        } else if item["type"] == "interface" {
            for child in item["items"].as_array().unwrap() {
                collect(child,names);
            }
        }
    }
    for item in result["abi"].as_array().unwrap() {
        collect(item, &mut names);
    }
    let mut matched = std::collections::BTreeMap::new();
    for entry in &casm.entry_points_by_type.external {
        let selector = format!("{:#x}", entry.selector);
        let name = names.get(&selector).unwrap();
        assert!(matched.insert(name,serde_json::json!({
            "selector":selector, "builtins":&entry.builtins
        })).is_none());
    }
    println!("{}",serde_json::json!(matched));
"""


def run(tree, root, tmp):
    source = (classes.HERE/"classes.rs").read_text()
    anchor = 'println!("{result}");'
    if source.count(anchor)!=1:
        raise ValueError("Class driver changed")
    src = tmp/"inspect.rs"
    src.write_text(source.replace(anchor,EXTRA))
    tool = tmp/"inspect"
    link.link(tree,tool,src)
    return {case:json.loads(subprocess.check_output([tool,case,root/case],env=ENV,cwd=tree))
            for case in classes.CASES}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    args = parser.parse_args()
    trees = [WORK/"base",WORK/"global"]
    pins = [revision(t) for t in trees]
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        inputs = classes.prepare(WORK.parents[1]/"starknet-zig",root)
        a,b = [run(tree,root,root) for tree in trees]
    if a != b or pins != [revision(t) for t in trees]:
        raise ValueError("Compiler or builtin differences")
    for name,entries in a.items():
        if not entries:
            raise ValueError("Missing external entry points")
        print(name,len(entries),[k for k,v in entries.items() if "pedersen" in v["builtins"]])
    with args.out.open("x") as out:
        json.dump(dict(compilers=pins,entries=a,inputs=inputs,jezero=classes.PIN,
                       driver=digest(Path(__file__)),sources=classes.local()),out,indent=2,sort_keys=True)
        out.write("\n")


if __name__=="__main__":
    main()
