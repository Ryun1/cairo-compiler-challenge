"""Expose exact gas checkpoint readings by forcing the existing diagnostic in a copy."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from examples import HERE,bench

FILE = "abi_dispatchers_tests.cairo"
ENTRY = "entry_point_gas_usage == 105800,"
NAME = "cairo_level_tests::abi_dispatchers_tests::test_validate_gas_cost"
PATTERN = re.compile(re.escape(NAME) + r' - Panicked with "Unexpected gas_usage:\n'
                     r'     call_building: `(\d+)`\.\n     serialization: `(\d+)`\.\n'
                     r'     entry_point: `(\d+)`\."\.')


def measure():
    trees = {"A":bench.WORK/"selection","B":bench.WORK/"elisionrun/numerals-gas"}
    tools = {arm:root/"target/release/cairo-test" for arm,root in trees.items()}
    def pins():
        return {arm:dict(**bench.revision(root),binary=bench.digest(tools[arm]))
                for arm,root in trees.items()}
    original = trees["A"]/bench.PROJECT/FILE
    assert original.read_bytes() == (trees["B"]/bench.PROJECT/FILE).read_bytes()
    report = dict(machine=bench.host(),revisions=pins(),fixture=bench.digest(original),samples=[])
    with tempfile.TemporaryDirectory(dir=bench.WORK) as tmp:
        project = Path(tmp)/"cairo_level_tests"
        shutil.copytree(original.parent,project)
        path=project/FILE
        s=path.read_text()
        assert s.count(ENTRY)==1
        path.write_text(s.replace(ENTRY,ENTRY.replace("105800","123456")))
        report["diagnostic_source"]=bench.digest(path)
        for arm in "ABBA":
            args=[tools[arm],"--starknet","--print-resource-usage","--filter", NAME,project]
            run=subprocess.run(args,cwd=trees[arm],env=bench.ENV,text=True,
                               capture_output=True,timeout=300)
            text=run.stdout+run.stderr
            readings=PATTERN.findall(text)
            if run.returncode!=1 or len(readings)!=1 or "0 passed; 1 failed" not in text:
                raise ValueError(text[-750:])
            report["samples"].append(dict(arm=arm,gas=list(map(int,readings[0]))))
    assert report["revisions"]==pins()
    return report


if __name__=="__main__":
    result=measure()
    print(result["samples"])
    with (HERE/"pilot"/"diagnostic.json").open("x") as out:
        json.dump(result,out,sort_keys=True,indent=2)
        out.write("\n")
