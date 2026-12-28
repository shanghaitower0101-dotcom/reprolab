"""Demonstration CLI, designed for the ReproLab container."""

import argparse
import os
import time
from pathlib import Path

from words import counts

parser = argparse.ArgumentParser()
parser.add_argument("--title", required=True)
args = parser.parse_args()
text = Path(os.environ["LEDGER_INPUT"]).read_text(encoding="utf-8")
lines = counts(text, os.getenv("LEDGER_STYLE", "lower"))
stamp = time.strftime("%H:%M", time.localtime(0))
report = "\n".join([f"{args.title} · {stamp}", *lines])
Path(os.environ["LEDGER_OUTPUT"], "summary.txt").write_text(report, encoding="utf-8")
print(report)
