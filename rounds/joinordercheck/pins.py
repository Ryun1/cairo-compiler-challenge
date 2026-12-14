from compiled_pair import HERE, Compilation
from joins import sources

SUITE = Compilation(
    ("uporder", "16cd0d6e568ca5f4fca6442813e1cf7173016d7b"),
    ("orderjoins", "72e1ca6779bb528bdc9c5fef869da64b1c6f9aa3"),
    sources(),
    HERE / "joins.json.gz",
)

if __name__ == "__main__":
    SUITE.build()
