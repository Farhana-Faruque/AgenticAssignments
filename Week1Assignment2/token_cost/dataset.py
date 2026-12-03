"""Loads the aligned English/Bangla prompt pairs."""
import csv
import hashlib
import sys


def load_dataset(path):
    """Return (rows, sha256 of the file). Exits on an empty dataset or cell."""
    text = path.read_bytes()
    rows = list(csv.DictReader(text.decode("utf-8-sig").splitlines(), delimiter="\t"))
    if not rows or any(not (r[k] or "").strip() for r in rows for k in ("id", "category", "english", "bangla")):
        sys.exit(f"{path.name}: empty dataset or empty cell")
    return rows, hashlib.sha256(text).hexdigest()
