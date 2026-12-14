"""Capture ordinary and opted release output from every compiler."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from score import HERE, WORK, TREES, policy
import emit


def collect(tree, arm):
    with TemporaryDirectory(dir=WORK/'elisionrun') as tmp:
        folder=Path(tmp)
        for name in ('views.cairo','trial.cairo'):
            (folder/name).write_text((HERE/name).read_text())
        for name in ('assemble.rs','program.rs'):
            text=(emit.HERE/name).read_text()
            if name=='program.rs':
                text=policy(text)
                # The baseline drops the option-setting block.
                text=text.replace('    let options = if matches!(mode, "default" | "ungassed")',
                                  '    let options = if mode == "default"')
            (folder/name).write_text(text)
        modes=('default','off','rollback','on','ungassed')
        with patch.object(emit,'HERE',folder),patch.object(emit,'MODES',modes):
            return emit.collect(tree,arm!='A')


if __name__=='__main__':
    assert __debug__
    [arm]=sys.argv[1:]
    out=HERE/f'emitted-{arm}.json'
    assert not out.exists()
    data=collect(WORK/'elisionrun'/TREES[arm],arm)
    with out.open('x') as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write('\n')
