"""Check the candidate also returns normally through the generated dispatcher."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from capture import PAIRS, ROOT, TREES, WORK, tested

if not __debug__:
    raise SystemExit("run without -O")

with TemporaryDirectory() as tmp:
    for name in ("threshold", "derived"):
        source = (ROOT / f"{name}.cairo").read_text()
        inverted = source.replace("if quantity != 0", "if quantity != 9")
        assert source != inverted
        path = Path(tmp) / f"{name}.cairo"
        path.write_text(inverted)
        pair = PAIRS[name]
        first = {}
        for arm in pair + pair[::-1]:
            result = tested(WORK / TREES[arm], path)["observe"]
            assert result["syscalls"] == {"LibraryCall": 1}
            assert first.setdefault(arm, result) == result
            if arm == pair[0]:
                assert result["result"] == "fail" and result["panic"].startswith("0x0")
            else:
                assert result["result"] == "ok" and "panic" not in result
        print(json.dumps({name: first}, sort_keys=True))
