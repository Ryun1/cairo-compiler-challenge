"""Original projects and full incremental checks for lowering implementation changes."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"siblings"))
import bench
from bench import cli, contracts, core, cycle, diagnostics, edits, maps, read, save, volume
import phases


class Comparison:
    def __init__(self, root, base, final, phase, lemmas):
        self.here=root
        self.names={"A":base[0],"B":final[0]}
        self.commits=[base[1],final[1]]
        self.phase=phase
        self.lemmas=lemmas
        self.trees={k:cycle.WORK/n for k,n in self.names.items()}

    def configure(self):
        bench.TREES=self.trees
        bench.NAMES=self.names
        bench.BASE,bench.FINAL=self.commits
        bench.configure()

    def sources(self):
        return {p:cycle.digest(HERE/p) for p in
                ("evaluate.py","phases.py","phases.rs","../siblings/bench.py",
                 "../contracts/client.rs","../contracts/measure_size.py",
                 "../contracts/link.py","../contracts/volume.py",
                 "../../forwarding/measure_projection.py")}

    def run(self,folder):
        if sys.platform!="darwin":
            raise ValueError("Use Darwin RSS units")
        folder.mkdir(parents=True,exist_ok=True)
        meta=dict(revisions=contracts.pin_cli(),machine=cycle.host(),scripts=self.sources())
        assert [meta["revisions"][k]["commit"] for k in "AB"]==self.commits
        if not (folder/"phases.json").exists():
            phases.run(folder/"phases.json",self.phase)
        if not (folder/"projects.json").exists():
            bench.projects(folder/"projects.json",meta)
        if not (folder/"volume.json").exists():
            volume.run(folder/"volume.json")
        if not (folder/"diagnostics.json").exists():
            diagnostics.measure(folder/"diagnostics.json",meta,self.names)
        if not (folder/"app.json").exists():
            with tempfile.TemporaryDirectory(dir=cycle.WORK) as tmp:
                rows=[dict(arm=k,**cli.application(self.trees[k],Path(tmp)/"out"))
                      for k in "ABBA"]
            save(folder/"app.json",dict(**meta,samples=rows))
        if not (folder/"core.json").exists():
            subprocess.run([sys.executable,HERE.parents[1]/"flow/core.py",folder/"core.json",
                            "--baseline",self.names["A"],"--candidate",self.names["B"]],check=True)
        if not (folder/"edits").exists():
            edits.measure(folder/"edits")
        assert contracts.pin_cli()==meta["revisions"]

    def verify(self,folder):
        for name,lemmas in self.lemmas.items():
            proof=subprocess.check_output(["lean","-j1","-M1000","-DwarningAsError=true",
                                           self.here/(name+".lean")],text=True)
            assert "sorryAx" not in proof
            assert all(name+"."+lemma in proof for lemma in lemmas)
        meta=read(folder/"projects.json")
        assert [meta["revisions"][k]["commit"] for k in "AB"]==self.commits
        assert meta["revisions"]["A"]["cargo_lock"]==meta["revisions"]["B"]["cargo_lock"]
        assert meta["scripts"]==self.sources()
        assert meta["project"]==read(HERE.parent/"contracts/profile.json")["project"]
        assert meta["libs"]["A"]["cairo_lang_lowering"]!=meta["libs"]["B"]["cairo_lang_lowering"]
        assert set(meta["libs"]["A"])==set(meta["libs"]["B"])
        for case in ("app","stake"):
            rows=meta["samples"][case]
            keys=("functions","statements","sierra","canonical")
            assert "".join(r["arm"] for r in rows)=="ABBA"*5
            assert len({tuple(r[k] for k in keys) for r in rows})==1
            assert all(0<r["compiler"]<=r["wall"]*1000 and min(r["us"],r["rss_bytes"])>0
                       for r in rows)
            print("|",case,"|"," | ".join(maps.summary(rows,k,d) for k,d in
                    (("compiler",10**6),("us",1000),("rss_bytes",2**20),("wall",1000))),"|")
        phases.verify(folder/"phases.json",self.phase)
        volume.verify(folder/"volume.json")
        diagnostics.check(folder/"diagnostics.json",meta)
        app=read(folder/"app.json")
        assert all(app[k]==meta[k] for k in ("machine","revisions","scripts"))
        rows=app["samples"]
        assert "".join(r["arm"] for r in rows)=="ABBA"
        assert all(r["size"]==87 and r["sha256"]==rows[0]["sha256"] for r in rows)
        control=read(folder/"core.json")
        assert not core.review(control)
        for arm in "AB":
            assert all(meta["revisions"][arm][k]==v for k,v in control["revisions"][arm].items())
        edits.review(folder/"edits",meta)

    def main(self):
        if not __debug__:
            raise ValueError("Enable assertions")
        parser=argparse.ArgumentParser()
        parser.add_argument("--run",type=Path)
        options=parser.parse_args()
        self.configure()
        if options.run:
            self.run(options.run)
        self.verify(options.run or self.here)


if __name__=="__main__":
    Comparison(HERE,("confluence","c3f906e732490ca24d428932a6f84f23cef27417"),
               ("ownedblocks","c9d332af84748a3cc9db682e60ed48bc54c587d4"),"reorganize",
               {"Rebuild":("commute","ordered","read_once","ownership")}).main()
