"""Validate the i128 product experiment against the existing typed product path."""
import importlib.util
from pathlib import Path

path=Path(__file__).resolve().parents[1]/"signedmul/review.py"
spec=importlib.util.spec_from_file_location("product_review",path)
review=importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
if __name__=="__main__":
    review.check("2c20b00c8543818e87d3acd05546aaeb643c9b89")
