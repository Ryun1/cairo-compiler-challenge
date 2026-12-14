"""Run exactly the counter workloads with coefficient normalization enabled."""
from run import run,sys

if __name__=="__main__":
    run("counter",("charges","eeba8580cb17838990a788393f29deb5fb2f81d8"),
        ("weights","fe1f47b902a1ff7b9b4000daf3b1551ba8abfd3f"),
        sys.argv[1] if len(sys.argv)>1 else "check","normalize")
