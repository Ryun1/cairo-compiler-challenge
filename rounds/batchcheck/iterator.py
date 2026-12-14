"""Replay the same calls after converting the counter to a core range."""
from run import run,sys

if __name__=="__main__":
    run("iterator",("charges","eeba8580cb17838990a788393f29deb5fb2f81d8"),
        ("rangefor","fca6bb064e78a9a06687e6a9bbff204e1942d78b"),
        sys.argv[1] if len(sys.argv)>1 else "check")
