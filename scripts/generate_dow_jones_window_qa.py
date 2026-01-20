#!/usr/bin/env python3
import argparse
import csv
import json
import math
import os
import random
from datetime import datetime


PRICE_COLUMNS = [
    "open",
    "high",
    "low",
    "close",
    "next_weeks_open",
    "next_weeks_close",
]

NUMERIC_COLUMNS = [
    "open",
    "high",
    "low",
    "close",
    "volume",
    "percent_change_price",
    "percent_change_volume_over_last_wk",
    "previous_weeks_volume",
    "next_weeks_open",
    "next_weeks_close",
    "percent_change_next_weeks_price",
    "days_to_next_dividend",
    "percent_return_next_dividend",
]

ROUND_DECIMALS = 1


def parse_date(value):
    return datetime.strptime(value, "%m/%d/%Y").strftime("%Y-%m-%d")


def parse_float(value):
    if value is None:
        return None
    value = value.strip()
    if value == "" or value.upper() == "NA":
        return None
    if value.startswith("$"):
        value = value[1:]
    return float(value)


def read_rows(path):
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = []
        for raw in reader:
            row = dict(raw)
            for col in NUMERIC_COLUMNS:
                row[col] = parse_float(raw.get(col))
            row["date"] = parse_date(raw["date"])
            rows.append(row)
    return rows


def mean(values):
    if not values:
        return None
    return sum(values) / len(values)


def pstdev(values):
    if len(values) < 2:
        return 0.0
    mu = mean(values)
    var = sum((x - mu) ** 2 for x in values) / len(values)
    return math.sqrt(var)


def pearson_corr(x, y):
    if len(x) < 2:
        return None
    mx = mean(x)
    my = mean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    if sx == 0 or sy == 0:
        return 0.0
    cov = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return cov / (sx * sy)


def unique_dates(rows):
    return sorted({r["date"] for r in rows})


def filter_week_range(rows, start_week, end_week, week_index):
    return [
        r
        for r in rows
        if start_week <= week_index[r["date"]] <= end_week
    ]


def pick_week_range(dates, rng, min_weeks=4):
    if len(dates) <= min_weeks:
        return 1, len(dates)
    start_idx = rng.randint(0, len(dates) - min_weeks)
    end_idx = start_idx + min_weeks - 1
    return start_idx + 1, end_idx + 1


def make_questions(rows, rng):
    questions_and_answers = []

    close_values = [r["close"] for r in rows if r["close"] is not None]
    volume_values = [r["volume"] for r in rows if r["volume"] is not None]
    pct_change = [r["percent_change_price"] for r in rows if r["percent_change_price"] is not None]

    avg_close = mean(close_values)
    questions_and_answers.append(
        {
            "question_text": "What is the average closing price in this window?",
            "answer": None if avg_close is None else round(avg_close, 1),
            "answer_generation_rule": "Compute the mean of all non-missing close values.",
            "answer_instruction": (
                f"Return the mean close value rounded to {ROUND_DECIMALS} decimals."
            ),
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 16.4,
        }
    )

    if close_values:
        max_row = max((r for r in rows if r["close"] is not None), key=lambda r: r["close"])
        min_row = min((r for r in rows if r["close"] is not None), key=lambda r: r["close"])
        questions_and_answers.append(
            {
                "question_text": "What is the maximum close value in this window?",
                "answer": round(max_row["close"], ROUND_DECIMALS),
                "answer_generation_rule": "Find the maximum close value.",
                "answer_instruction": (
                    f"Return the maximum close value rounded to {ROUND_DECIMALS} decimals."
                ),
                "answer_type": "float",
                "metric": "MAE",
                "example_answer": 28.1,
            }
        )

    avg_volume = mean(volume_values)
    questions_and_answers.append(
        {
            "question_text": "What is the average trading volume in this window?",
            "answer": None if avg_volume is None else round(avg_volume, 1),
            "answer_generation_rule": "Compute the mean of all non-missing volume values.",
            "answer_instruction": "Return the mean volume rounded to one decimal place.",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 158234512.6,
        }
    )

    if pct_change:
        pos_count = sum(1 for v in pct_change if v > 0)
        pos_ratio = pos_count / len(pct_change)
        questions_and_answers.append(
            {
                "question_text": "What fraction of rows have positive percent_change_price?",
                "answer": round(pos_ratio, ROUND_DECIMALS),
                "answer_generation_rule": "Count percent_change_price > 0 and divide by non-missing count.",
                "answer_instruction": (
                    f"Return the fraction rounded to {ROUND_DECIMALS} decimals."
                ),
                "answer_type": "float",
                "metric": "MAE",
                "example_answer": 0.6,
            }
        )

    # Correlation between open and close
    open_values = [r["open"] for r in rows if r["open"] is not None and r["close"] is not None]
    close_values_corr = [r["close"] for r in rows if r["open"] is not None and r["close"] is not None]
    corr = pearson_corr(open_values, close_values_corr)
    questions_and_answers.append(
        {
            "question_text": "What is the correlation between open and close prices in this window?",
            "answer": None if corr is None else round(corr, ROUND_DECIMALS),
            "answer_generation_rule": "Compute Pearson correlation between open and close values.",
            "answer_instruction": (
                f"Return the correlation rounded to {ROUND_DECIMALS} decimals."
            ),
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 1.0,
        }
    )

    window_pct = [
        r["percent_change_price"]
        for r in rows
        if r["percent_change_price"] is not None
    ]
    avg_window_pct = mean(window_pct)
    questions_and_answers.append(
        {
            "question_text": "What is the average percent_change_price in this window?",
            "answer": None if avg_window_pct is None else round(avg_window_pct, ROUND_DECIMALS),
            "answer_generation_rule": "Compute the mean of percent_change_price values.",
            "answer_instruction": (
                f"Return the mean rounded to {ROUND_DECIMALS} decimals."
            ),
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 0.0,
        }
    )

    dates = unique_dates(rows)
    week_index = {d: i + 1 for i, d in enumerate(dates)}
    start_week, end_week = pick_week_range(dates, rng)
    subset_rows = filter_week_range(rows, start_week, end_week, week_index)

    subset_close = [r["close"] for r in subset_rows if r["close"] is not None]
    subset_volume = [r["volume"] for r in subset_rows if r["volume"] is not None]
    subset_pct = [
        r["percent_change_price"]
        for r in subset_rows
        if r["percent_change_price"] is not None
    ]

    subset_avg_close = mean(subset_close)
    questions_and_answers.append(
        {
            "question_text": f"From week {start_week} to week {end_week}, what is the average closing price?",
            "answer": None if subset_avg_close is None else round(subset_avg_close, ROUND_DECIMALS),
            "answer_generation_rule": "Filter rows by week range and compute the mean close.",
            "answer_instruction": (
                f"Return the mean close rounded to {ROUND_DECIMALS} decimals."
            ),
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 17.1,
        }
    )

    subset_avg_volume = mean(subset_volume)
    questions_and_answers.append(
        {
            "question_text": f"From week {start_week} to week {end_week}, what is the average volume?",
            "answer": None if subset_avg_volume is None else round(subset_avg_volume, 1),
            "answer_generation_rule": "Filter rows by week range and compute the mean volume.",
            "answer_instruction": "Return the mean volume rounded to one decimal place.",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 142355123.8,
        }
    )

    subset_sd_close = pstdev(subset_close) if subset_close else None
    questions_and_answers.append(
        {
            "question_text": f"From week {start_week} to week {end_week}, what is the standard deviation of close?",
            "answer": None if subset_sd_close is None else round(subset_sd_close, ROUND_DECIMALS),
            "answer_generation_rule": "Filter rows by week range and compute the population standard deviation of close.",
            "answer_instruction": (
                f"Return the standard deviation rounded to {ROUND_DECIMALS} decimals."
            ),
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 0.5,
        }
    )

    subset_avg_pct = mean(subset_pct)
    questions_and_answers.append(
        {
            "question_text": f"From week {start_week} to week {end_week}, what is the average percent_change_price?",
            "answer": None if subset_avg_pct is None else round(subset_avg_pct, ROUND_DECIMALS),
            "answer_generation_rule": "Filter rows by week range and compute the mean percent_change_price.",
            "answer_instruction": (
                f"Return the mean rounded to {ROUND_DECIMALS} decimals."
            ),
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 0.0,
        }
    )

    cot_instructions = [
        "Compute the mean of all non-missing close values and round to one decimal place.",
        "Find the maximum close value and round to one decimal place.",
        "Compute the mean of all non-missing volume values and round to one decimal place.",
        "Count percent_change_price > 0 and divide by total non-missing count; round to one decimal place.",
        "Compute Pearson correlation between open and close; round to one decimal place.",
        "Extract percent_change_price values across the window. Compute the mean and round to one decimal place.",
        "Extract rows within the week range. Compute the mean close and round to one decimal place.",
        "Extract rows within the week range. Compute the mean volume and round to one decimal place.",
        "Extract rows within the week range. Compute the standard deviation of close and round to one decimal place.",
        "Extract rows within the week range. Compute the mean percent_change_price and round to one decimal place.",
    ]

    if len(cot_instructions) != len(questions_and_answers):
        raise ValueError("cot_instructions length does not match questions_and_answers.")

    for idx, (qa, cot) in enumerate(zip(questions_and_answers, cot_instructions), start=1):
        qa["cot_instruction"] = cot
        qa["question_id"] = f"dow_{idx}"

    return questions_and_answers


def process_directory(input_dir, output_file, include_data, seed):
    rng = random.Random(seed)
    files = [f for f in os.listdir(input_dir) if f.endswith(".csv")]
    files.sort()
    with open(output_file, "w", encoding="utf-8") as f_out:
        for fname in files:
            path = os.path.join(input_dir, fname)
            rows = read_rows(path)
            dates = unique_dates(rows)
            week_index = {d: i + 1 for i, d in enumerate(dates)}
            record = {
                "window_id": os.path.splitext(fname)[0],
                "qa_pairs": make_questions(rows, rng),
            }
            if include_data:
                record["input_context"] = {
                    "date": [f"week{week_index[r['date']]}" for r in rows],
                    "open": [r["open"] for r in rows],
                    "close": [r["close"] for r in rows],
                    "volume": [r["volume"] for r in rows],
                    "percent_change_price": [r["percent_change_price"] for r in rows],
                }
            f_out.write(json.dumps(record) + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Generate QA pairs for Dow Jones windowed CSV files."
    )
    parser.add_argument(
        "--input-dir",
        default="../data/dow_jones_by_window",
        help="Directory containing windowed Dow Jones CSV files.",
    )
    parser.add_argument(
        "--output",
        default="../data/dow_jones_window_qa.jsonl",
        help="Output JSONL file.",
    )
    parser.add_argument(
        "--no-include-data",
        action="store_false",
        dest="include_data",
        help="Do not include window data in the output.",
    )
    parser.set_defaults(include_data=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    process_directory(args.input_dir, args.output, args.include_data, args.seed)


if __name__ == "__main__":
    main()
