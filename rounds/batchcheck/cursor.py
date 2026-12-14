"""Exercise cursor and range proofs on the same typed inputs."""
from run import run,sys

if __name__=="__main__":
    run("iterator",("rangefor","fca6bb064e78a9a06687e6a9bbff204e1942d78b"),
        ("rangecursor","7c6cc792ad8e6376cd7b2fd8fdb0d2e966dc99dc"),
        sys.argv[1] if len(sys.argv)>1 else "check","cursor")
