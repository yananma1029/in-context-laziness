#!/usr/bin/env python3
import argparse
import csv
import os


def quarter_from_month(month):
    return (month - 1) // 3 + 1


def split_by_quarter(input_path, output_dir):
    with open(input_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows_by_quarter = {}
        for row in reader:
            year = row.get("year")
            month = row.get("month")
            if not year or not month:
                continue
            quarter = quarter_from_month(int(month))
            key = f"{year}_Q{quarter}"
            rows_by_quarter.setdefault(key, []).append(row)

    os.makedirs(output_dir, exist_ok=True)
    for key, rows in sorted(rows_by_quarter.items()):
        out_path = os.path.join(output_dir, f"pm_{key}.csv")
        with open(out_path, "w", encoding="utf-8", newline="") as out_f:
            writer = csv.DictWriter(out_f, fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Wrote {len(rows)} rows to {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Split Beijing PM data by quarter.")
    parser.add_argument(
        "--input",
        default="../data/beijing_pm.csv",
        help="Path to beijing_pm.csv",
    )
    parser.add_argument(
        "--output-dir",
        default="../data/pm_by_quarter",
        help="Directory to store per-quarter CSV files",
    )
    args = parser.parse_args()
    split_by_quarter(args.input, args.output_dir)


if __name__ == "__main__":
    main()
