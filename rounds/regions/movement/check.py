"""Exercise stable edit scheduling independently of its predecessor."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ownedblocks"))
from evaluate import Comparison

ROUND=Comparison(HERE,("ownedblocks","c9d332af84748a3cc9db682e60ed48bc54c587d4"),
                 ("movement","be9adca5a78c96f97d54718e9f057b0a0b5c2a66"), "movement",
                 {"Movement":("insert","erase","safe","all","batch","by_label","identity")})

if __name__=="__main__":
    ROUND.main()
