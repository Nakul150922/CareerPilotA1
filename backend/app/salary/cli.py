"""Command-line tools.

    python -m app.salary.cli validate data/my_salaries.csv
    python -m app.salary.cli train data/my_salaries.csv --currency INR
"""
from __future__ import annotations

import argparse
import json
import sys

from ..errors import CareerPilotError
from .data_quality import read_salary_csv, validate_salary_frame
from .training import train_and_save


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="careerpilot-salary")
    sub = parser.add_subparsers(dest="command", required=True)
    v = sub.add_parser("validate", help="Validate a salary CSV and print a data-quality report")
    v.add_argument("csv")
    t = sub.add_parser("train", help="Train and evaluate a RandomForest on a validated CSV")
    t.add_argument("csv")
    t.add_argument("--currency", required=True, help="Train on rows in this currency only (no FX conversion)")
    t.add_argument("--min-rows", type=int, default=None)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            _, report = validate_salary_frame(read_salary_csv(args.csv))
            print(json.dumps(report.to_dict(), indent=2))
        else:
            kwargs = {"min_rows": args.min_rows} if args.min_rows else {}
            print(json.dumps(train_and_save(args.csv, args.currency, **kwargs), indent=2))
    except CareerPilotError as exc:
        print(f"error [{exc.code}]: {exc.message}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
