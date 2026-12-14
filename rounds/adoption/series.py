"""Create or replay a sequence using only a local Git tree and Python 3."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
BASE = "5972a12ede7ef3e197da187f10c5ff20ca47278b"
END = "c8dca1b63e233152403504109340fd9989e9f4c2"
PARTS = [
    ("early", "f8bc09b8f"), ("analysis", "21f6122dc"), ("parameters", "cd5b86c85"),
    ("targets", "9a084da44"), ("subtotals", "39d5250b3"), ("loops", "dd1a93fa7"),
    ("signed", "aa638b04d"), ("overlays", "f5b992d6d"), ("witnesses", "7e031e1e8"),
    ("scheduling", "afdb2e113"), ("integers", "32495addc"), ("cursors", "077c9d25b"),
    ("integration", END),
]
SCOPE = ["corelib", "crates", "tests"]
ENV = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_LAZY_FETCH="1")
DIFF = ["diff", "--binary", "--no-ext-diff", "--no-textconv", "--full-index",
        "--no-renames", "--diff-algorithm=myers", "--no-indent-heuristic"]


def git(repo, *cmd, data=b""):
    return subprocess.run(["git", "-C", repo, *cmd], input=data, env=ENV,
                          check=True, stdout=subprocess.PIPE).stdout


def sha(repo, expr):
    return git(repo, "rev-parse", "--verify", expr).decode().strip()


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def project(repo, commit):
    data = git(repo, "ls-tree", "-z", commit)
    return git(repo, "mktree", "-z", data=b"".join(
        r+b"\0" for r in data.split(b"\0") if r and not r.endswith(b"\tresearch")
    )).decode().strip()


def generate(repo):
    tree = sha(repo, BASE+"^{tree}")
    require(tree == project(repo, BASE), "unexpected research directory")
    items = []
    prior = BASE
    for i, (name, short) in enumerate(PARTS, 1):
        commit = sha(repo, short+"^{commit}")
        git(repo, "merge-base", "--is-ancestor", prior, commit)
        target = project(repo, commit)
        patch = git(repo, *DIFF, prior, commit, "--", *SCOPE)
        require(bool(patch), "empty patch")
        path = HERE / f"{i:02}-{name}.patch.gz"
        packed = gzip.compress(patch, compresslevel=9, mtime=0)
        path.write_bytes(packed)
        items.append(dict(source=commit, before=tree, after=target, file=path.name,
                          compressed=digest(packed), patch=digest(patch),
                          modules={k:sha(repo, commit+":"+k) for k in SCOPE}))
        prior, tree = commit, target
    return json.dumps(items, indent=2)+"\n"


def unpack(i, item, blob):
    label, rev = PARTS[i]
    require(item["file"] == f"{i+1:02}-{label}.patch.gz" and
            item["source"].startswith(rev), "wrong sequence")
    require(digest(blob) == item["compressed"], "damaged archive")
    data = gzip.decompress(blob)
    require(digest(data) == item["patch"], "damaged patch")
    return data


def apply(out, tree, i, item, blob):
    require(item["before"] == tree, "wrong input")
    payload = unpack(i, item, blob)
    git(out, "apply", "--cached", "--whitespace=nowarn", "-", data=payload)
    result = git(out, "write-tree").decode().strip()
    require(result == item["after"], "projected tree mismatch")
    require({k:sha(out, result+":"+k) for k in SCOPE} == item["modules"], "module mismatch")
    return result


def reject(msg, f, *args):
    try:
        f(*args)
    except ValueError as e:
        require(str(e) == msg, "unexpected failure")
    else:
        raise ValueError("negative control accepted")


def replay(repo, manifest, export):
    items = json.loads(manifest)
    require(len(items) == len(PARTS), "incomplete manifest")
    base = sha(repo, BASE+"^{tree}")
    with tempfile.TemporaryDirectory() as name:
        out = Path(name)
        git(out, "init", "--bare", "--quiet", "--template=")
        # Only the original tree, no branches, commits or candidate objects.
        pack = git(repo, "pack-objects", "--revs", "--stdout", data=(base+"\n").encode())
        git(out, "index-pack", "--stdin", data=pack)
        git(out, "read-tree", base)
        tree = base
        for i, item in enumerate(items):
            path = HERE/f"{i+1:02}-{PARTS[i][0]}.patch.gz"
            data = path.read_bytes()
            reject("damaged archive", unpack, i, item, data[:-1])
            reject("damaged patch", unpack, i, dict(item, patch=""), data)
            reject("wrong sequence", unpack, i, items[i-1], data)
            reject("wrong input", apply, out, "", i, item, data)
            tree = apply(out, tree, i, item, data)
            print(path.name, tree)
        one = git(out, *DIFF, "--cached", base)
        git(out, "read-tree", base)
        git(out, "apply", "--cached", "--whitespace=nowarn", "-", data=one)
        require(git(out,"write-tree").decode().strip()==tree, "combined replay mismatch")
        if export:
            with export.open("xb") as f:
                f.write(one)
        print("Combined", digest(one), len(one), "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("--export", type=Path, help="write one combined git diff to a new file")
    parser.add_argument("--generate", action="store_true", help="maintainer only, requires full fork history")
    args = parser.parse_args()
    index = HERE/"series.json"
    if args.generate:
        index.write_text(generate(args.repo))
    replay(args.repo, index.read_text(), args.export)
