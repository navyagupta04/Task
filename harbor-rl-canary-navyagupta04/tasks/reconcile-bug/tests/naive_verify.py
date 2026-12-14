"""Intentionally vulnerable demonstration; NOT called by test.sh."""
from pathlib import Path
from verify import Runner, csv_text, expected
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("candidate", type=Path)
args = parser.parse_args()
passed = Runner(args.candidate).run("memorized", csv_text([
    ["public-example", "2026-01-01T00:00:00Z", "12.34", "VALID"]
]), expected(1234, 1))
print("1.00" if passed else "0.00")
