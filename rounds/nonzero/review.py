"""Recheck the successful guard and every adverse counter."""
from pathlib import Path
import sys

import fixtures

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"relations"))
from review import review


if __name__=="__main__":
    changes=review(HERE,fixtures.bench,
        "359688554fe4456c42cae1730ba5c16304d8e0d0","676c2ab072ad34443eeb3b8536020a6784e12023",
        29,"Dominated.lean",(18,18,8),{(f"pairs_u{w}","holes",1,33 if w==128 else 97)
                                      for w in (8,16,32,64,128)})
    assert ("cases::cases::invoices_96","steps",4257,3307) in changes
    assert all("u256" not in n for n,_,_,_ in changes)
