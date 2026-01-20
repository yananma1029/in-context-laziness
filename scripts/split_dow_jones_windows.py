#!/usr/bin/env python3
import argparse
import csv
import math
import os
from datetime import datetime


def parse_date(value):
    return datetime.strptime(value, "%m/%d/%Y")


def read_rows(path):
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = [row for row in reader]
    return rows


def unique_week_dates(rows):
    dates = sorted({parse_date(r["date"]) for r in rows})
    return dates


def compute_start_indices(total_weeks, window_weeks, num_files):
    max_start = total_weeks - window_weeks
    if max_start < 0:
        raise ValueError("window_weeks is larger than total weeks")
    if num_files == 1:
        return [0]
    starts = []
    for i in range(num_files):
        pos = i * max_start / (num_files - 1)
        starts.append(int(round(pos)))
    starts = sorted(set(starts))
    return starts


def write_window(rows, dates, start_idx, window_weeks, out_path):
    window_dates = set(dates[start_idx : start_idx + window_weeks])
    window_rows = [r for r in rows if parse_date(r["date"]) in window_dates]
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(window_rows)
    return window_rows


def main():
    parser = argparse.ArgumentParser(description="Split dow_jones_index.data into windowed CSV files.")
    parser.add_argument(
        "--input",
        default="../data/dow+jones+index/dow_jones_index.data",
        help="Input dow_jones_index.data file",
    )
    parser.add_argument(
        "--output-dir",
        default="../data/dow_jones_by_window",
        help="Output directory for windowed CSV files",
    )
    parser.add_argument("--window-weeks", type=int, default=14, help="Window size in weeks")
    parser.add_argument("--num-files", type=int, default=5, help="Number of output files")
    args = parser.parse_args()

    rows = read_rows(args.input)
    dates = unique_week_dates(rows)
    starts = compute_start_indices(len(dates), args.window_weeks, args.num_files)

    os.makedirs(args.output_dir, exist_ok=True)
    for i, start_idx in enumerate(starts, start=1):
        out_name = f"dow_jones_window_{i:02d}.csv"
        out_path = os.path.join(args.output_dir, out_name)
        window_rows = write_window(rows, dates, start_idx, args.window_weeks, out_path)
        window_start = dates[start_idx].strftime("%Y-%m-%d")
        window_end = dates[start_idx + args.window_weeks - 1].strftime("%Y-%m-%d")
        print(
            f"{out_name}: weeks {window_start} to {window_end}, rows={len(window_rows)}"
        )


if __name__ == "__main__":
    main()


'''
python in-context-laziness/scripts/split_dow_jones_windows.py \
  --window-weeks 14 \
  --num-files 5 \
  --output-dir in-context-laziness/data/dow_jones_by_window
'''