"""Link the edit driver with release benchmark dependencies for either checkout."""
from pathlib import Path
import sys
import tempfile
import shutil

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "incremental"))
import check

def link(tree, output, source="edit.rs"):
    tree = tree.resolve()
    with tempfile.TemporaryDirectory(dir=check.WORK) as directory:
        check.HERE = Path(directory)
        shutil.copy2(HERE / source, check.HERE / "edit.rs")
        if source == "stack.rs" and tree.name == "guards":
            file = check.HERE/"edit.rs"
            file.write_text(file.read_text().replace(
                "stack.finish_outputs(std::slice::from_ref(&id));", "stack.update_offset_by_max();"))
        binary = check.driver(tree, Path(directory))
        shutil.copy2(binary, output)

if __name__ == "__main__":
    link(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:])
