"""Measure OpenZeppelin's Falcon-512 and ECDSA-STARK verifiers, unedited, in ABBA order."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"flow"))
from measure import ENV, WORK, digest, host, parse, revision, verify

PIN = "bece5c07eeea5784e570c01108ec000d2d04ae40"
CORELIB = "1dbf8982484a6a085a143f2352dfbc716261c50c60551eb03bff5f0167260ad9"
URL = "https://scarbs.xyz/api/v1/dl/corelib_imports/0.1.3"
# Digest of the sorted {path: sha256} map of every materialized OZ and corelib_imports file.
VERIFIER = ("24ad48332f8f7d0041001d907be68432ee46ab9c7bca9bead67ba02ce282ba77", 22)
CRATES = {"pqbench_interface":"bench_interface", "pqbench_ntt":"ntt",
          "pqbench_falcon_512":"falcon_512", "pqbench_ecdsa_stark":"ecdsa_stark"}
DEPS = {"pqbench_interface":[], "pqbench_ntt":["corelib_imports"],
        "pqbench_falcon_512":["corelib_imports","pqbench_interface","pqbench_ntt"],
        "pqbench_ecdsa_stark":["pqbench_interface"], "corelib_imports":[],
        "falcon_vectors":[*CRATES]}
TRACKS = ("blake", "shake", "ecdsa")


def config():
    # Overrides replace the global settings. Only the vectors crate keeps cfg(test).
    out = ["[crate_roots]", *(f'{c} = "{c}"' for c in DEPS), "[config.global]", 'edition = "2024_07"']
    for c, deps in DEPS.items():
        out += [f"[config.override.{c}]", f'edition = "{"2023_10" if c=="corelib_imports" else "2024_07"}"']
        out += [] if c=="falcon_vectors" else ["cfg_set = []"]
        out.append("dependencies = { "+", ".join(f'{d} = {{ discriminator = "{d}" }}' for d in deps)+" }")
    return "\n".join(out)+"\n"


def corelib(path):
    data = path.read_bytes() if path else urllib.request.urlopen(URL, timeout=60).read()
    if hashlib.sha256(data).hexdigest()!=CORELIB:
        raise ValueError("corelib_imports checksum")
    raw = subprocess.run(["zstd","-dc"],input=data,stdout=subprocess.PIPE,check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        return tar.extractfile("corelib_imports-0.1.3/src/lib.cairo").read()


def materialize(repo, out, tarball=None):
    def git(*cmd):
        return subprocess.check_output(["git", *cmd], cwd=repo)
    for name, crate in CRATES.items():
        root = f"crates/{crate}/src"
        for f in git("ls-tree","-r","--name-only",PIN,"--",root).decode().splitlines():
            path = out/name/Path(f).relative_to(root)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(git("show", PIN+":"+f))
    (out/"corelib_imports").mkdir()
    (out/"corelib_imports/lib.cairo").write_bytes(corelib(tarball))
    (out/"falcon_vectors").mkdir()
    (out/"falcon_vectors/lib.cairo").write_bytes((HERE/"vectors.cairo").read_bytes())
    (out/"cairo_project.toml").write_text(config())
    return {str(f.relative_to(out)):digest(f) for f in out.rglob("*") if f.is_file()}


def verifier(inputs):
    files = {k:v for k,v in inputs.items() if k.split("/")[0] in (*CRATES, "corelib_imports")}
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(), len(files)


def local():
    return {k:digest(HERE/k) for k in ("falcon.py","falcon.rs","vectors.cairo")}


def tests():
    return len(re.findall(r"^\s*#\[test\]", (HERE/"vectors.cairo").read_text(), re.M))


def costs(vm):
    # Verification cost: verify_<entry> minus baseline_<entry>, for every counter.
    short = {n.rsplit("::",1)[1]:r for n,r in vm.items()}
    pairs = {n[7:] for n in short if n.startswith("verify_")}
    if pairs!={n[9:] for n in short if n.startswith("baseline_")} or not pairs:
        raise ValueError("Unpaired entries")
    for track in TRACKS:
        if not any(e.startswith(track) for e in pairs):
            raise ValueError("Missing track "+track)
    out = {}
    for e in sorted(pairs):
        v, b = short["verify_"+e], short["baseline_"+e]
        out[e] = {k:v.get(k,0)-b.get(k,0) for k in sorted(v.keys()|b.keys())}
    return out


def review(data):
    if data["oz"]!=PIN or data["corelib"]!=CORELIB or data["local"]!=local():
        raise ValueError("Unexpected source")
    if verifier(data["inputs"])!=VERIFIER:
        raise ValueError("Verifier input changed")
    if data["inputs"]["falcon_vectors/lib.cairo"]!=data["local"]["vectors.cairo"] or \
       data["inputs"]["cairo_project.toml"]!=hashlib.sha256(config().encode()).hexdigest():
        raise ValueError("Harness input changed")
    rows = data["samples"]
    count = tests()
    if any(len(r["vm"])!=count for r in rows):
        raise ValueError("Missing tests")
    changes = verify(dict(samples=rows))
    if changes and data["revisions"]["A"]==data["revisions"]["B"]:
        raise ValueError("Control differs")
    result = {r["arm"]:costs(r["vm"]) for r in rows[:2]}
    for arm, entries in result.items():
        for e, c in entries.items():
            print(arm, e, "gas", c["gas"], "steps", c["steps"])
    print(len({n for n,_,_,_ in changes}), "changed of", count)
    worse = [k for k,v in result["B"]["ecdsa"].items() if v>result["A"]["ecdsa"].get(k,0)]
    if worse:
        raise ValueError("ECDSA control regressed: "+", ".join(worse))
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--baseline", default="base")
    p.add_argument("--candidate", required=True)
    p.add_argument("--repo", type=Path, default=WORK.parents[1]/"cairo-pq-verifiers")
    p.add_argument("--corelib", type=Path, help="corelib_imports-0.1.3.tar.zst, else fetched")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use new output")
    trees = {"A":WORK/args.baseline, "B":WORK/args.candidate}
    tools = {a:WORK/(t.name+"-falcon") for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),driver=digest(tools[a])) for a,t in trees.items()}
    data = dict(machine=host(), oz=PIN, corelib=CORELIB, local=local(), revisions=pins(), samples=[])
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        data["inputs"] = materialize(args.repo, Path(tmp), args.corelib)
        for arm in "ABBA":
            out = subprocess.check_output([tools[arm], tmp], text=True, cwd=trees[arm], env=ENV, timeout=3600)
            size = int(re.search(r"^statements (\d+)$", out, re.M).group(1))
            data["samples"].append(dict(arm=arm, statements=size, vm=parse(out, tests())))
            print(arm, flush=True)
    if data["revisions"]!=pins():
        raise ValueError("Changed compiler")
    review(data)
    with args.output.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
