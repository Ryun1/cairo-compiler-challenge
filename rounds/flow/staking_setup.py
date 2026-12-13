"""Materialize only the source revisions pinned by the upstream staking benchmark."""
import json
from pathlib import Path
import re
import subprocess

from measure import WORK, digest

ROOT = WORK/"flow-staking"
BENCH = WORK/"base/tests/benches"
TEMPLATE = BENCH/"staking/cairo_project.toml.template"
SOURCE = BENCH/"common/staking.rs"
PACKAGES = [("STAKING","staking","STAKING_SRC"),
            ("OPENZEPPELIN","openzeppelin","OZ_SRC"),
            ("STARKWARE_UTILS","starkware_utils","UTILS_SRC")]


def pins():
    values = dict(re.findall(r'^const (\w+): &str = "([^"]+)";', SOURCE.read_text(), re.M))
    return {name:(values[key+"_REPO_URL"],values[key+"_REV"]) for key,name,_ in PACKAGES}


def config():
    template = TEMPLATE.read_text()
    for _,name,var in PACKAGES:
        template = template.replace("{"+var+"}",json.dumps(str(ROOT/name),ensure_ascii=False)[1:-1])
    return template


def verify():
    if (ROOT/"cairo_project.toml").read_text() != config():
        raise ValueError("Project changed")
    for name,(_,rev) in pins().items():
        def git(*args):
            return subprocess.check_output(["git",*args],cwd=ROOT/name,text=True).strip()
        if git("rev-parse","HEAD")!=rev or git("status","--porcelain","--ignored"):
            raise ValueError("Wrong or dirty dependency: "+name)
    return dict(template=digest(TEMPLATE),source=digest(SOURCE),pins=pins())


def setup():
    ROOT.mkdir(exist_ok=True)
    for name,(url,rev) in pins().items():
        if not url.startswith("https://github.com/") or not re.fullmatch("[a-f0-9]{40}",rev):
            raise ValueError("Expected a pinned GitHub source")
        dest = ROOT/name
        if dest.exists() and subprocess.run(["git","rev-parse","--verify","HEAD"],
                cwd=dest,capture_output=True).returncode==0:
            continue
        dest.mkdir(exist_ok=True)
        for step in [["init","-q"],["fetch","--depth","1",url,rev],["checkout","--detach",rev]]:
            subprocess.run(["git",*step],cwd=dest,check=True,timeout=180)
    path = ROOT/"cairo_project.toml"
    if not path.exists():
        path.write_text(config())
    print(verify())


if __name__=="__main__":
    setup()
