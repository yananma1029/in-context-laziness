#!/usr/bin/env python3
import argparse
import csv
import json
import os
import random
import statistics
from datetime import datetime


PM_COLUMNS = [
    "No",
    "year",
    "month",
    "day",
    "hour",
    "pm2.5",
    "DEWP",
    "TEMP",
    "PRES",
    "cbwd",
    "Iws",
    "Is",
    "Ir",
]


def parse_float(value):
    if value is None:
        return None
    value = value.strip()
    if value == "" or value.upper() == "NA":
        return None
    return float(value)


def parse_int(value):
    if value is None:
        return None
    value = value.strip()
    if value == "" or value.upper() == "NA":
        return None
    return int(value)


def load_month_csv(path):
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for raw in reader:
            row = {
                "No": parse_int(raw.get("No")),
                "year": parse_int(raw.get("year")),
                "month": parse_int(raw.get("month")),
                "day": parse_int(raw.get("day")),
                "hour": parse_int(raw.get("hour")),
                "pm2.5": parse_float(raw.get("pm2.5")),
                "DEWP": parse_float(raw.get("DEWP")),
                "TEMP": parse_float(raw.get("TEMP")),
                "PRES": parse_float(raw.get("PRES")),
                "cbwd": raw.get("cbwd"),
                "Iws": parse_float(raw.get("Iws")),
                "Is": parse_float(raw.get("Is")),
                "Ir": parse_float(raw.get("Ir")),
            }
            rows.append(row)
    return rows


def format_timestamp(row):
    return f"{row['year']:04d}-{row['month']:02d}-{row['day']:02d} {row['hour']:02d}:00"


def mean(values):
    if not values:
        return None
    return sum(values) / len(values)


def pstdev(values):
    if len(values) < 2:
        return 0.0
    return statistics.pstdev(values)


def pick_random_day(rows, rng):
    days = sorted({r["day"] for r in rows})
    return rng.choice(days)


def filter_day(rows, day):
    return [r for r in rows if r["day"] == day]


def make_questions(rows, rng):
    pm_values = [r["pm2.5"] for r in rows if r["pm2.5"] is not None]
    temp_values = [r["TEMP"] for r in rows if r["TEMP"] is not None]
    pres_values = [r["PRES"] for r in rows if r["PRES"] is not None]

    questions_and_answers = []

    avg_pm = mean(pm_values)
    questions_and_answers.append(
        {
            "question_text": "What is the average PM2.5 level?",
            "answer": None if avg_pm is None else round(avg_pm, 1),
            "answer_generation_rule": "Compute the mean of all non-missing PM2.5 values.",
            "answer_instruction": "Return the mean PM2.5 value rounded to one decimal place.",
            "cot_instruction": "Collect all non-missing PM2.5 values for the month. Compute their mean and round to one decimal place.",
            "question_id": "weather_1",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 95.3,
        }
    )

    if pm_values:
        max_row = max((r for r in rows if r["pm2.5"] is not None), key=lambda r: r["pm2.5"])
        questions_and_answers.append(
            {
                "question_text": "What is the maximum PM2.5 value?",
                "answer": round(max_row["pm2.5"], 1),
                "answer_generation_rule": "Find the maximum non-missing PM2.5 value.",
                "answer_instruction": "Return the maximum PM2.5 value rounded to one decimal place.",
                "cot_instruction": "Scan through all the PM2.5 values. Find the maximum PM2.5 value. Return the value rounded to one decimal place.",
                "question_id": "weather_2",
                "answer_type": "float",
                "metric": "MAE",
                "example_answer": 320.5,
            }
        )

    if pm_values:
        high_count = sum(1 for v in pm_values if v > 150)
        high_pct = (high_count / len(pm_values)) * 100
        questions_and_answers.append(
            {
                "question_text": "What percentage of hours have PM2.5 greater than 150?",
                "answer": round(high_pct, 1),
                "answer_generation_rule": "Count PM2.5 values > 150 and divide by non-missing count, then convert to percent.",
                "answer_instruction": "Return the percentage of hours with PM2.5 > 150, rounded to one decimal place.",
                "cot_instruction": "Count non-missing PM2.5 values greater than 150. Divide by the total non-missing PM2.5 count, multiply by 100 to get the percentage, and round to one decimal place.",
                "question_id": "weather_3",
                "answer_type": "float",
                "metric": "MAE",
                "example_answer": 12.4,
            }
        )

    avg_temp = mean(temp_values)
    questions_and_answers.append(
        {
            "question_text": "What is the average temperature (TEMP) for this month?",
            "answer": None if avg_temp is None else round(avg_temp, 1),
            "answer_generation_rule": "Compute the mean of all TEMP values.",
            "answer_instruction": "Return the mean TEMP rounded to one decimal place.",
            "cot_instruction": "Collect all non-missing TEMP values for the month. Compute their mean and round to one decimal place.",
            "question_id": "weather_4",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 3.6,
        }
    )

    temp_sd = pstdev(temp_values) if temp_values else None
    questions_and_answers.append(
        {
            "question_text": "What is the standard deviation of temperature (TEMP) for this month?",
            "answer": None if temp_sd is None else round(temp_sd, 1),
            "answer_generation_rule": "Compute the population standard deviation of non-missing TEMP values.",
            "answer_instruction": "Return the temperature standard deviation rounded to one decimal place.",
            "cot_instruction": "Collect all non-missing TEMP values for the month. Compute the population standard deviation and round to one decimal place.",
            "question_id": "weather_5",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 8.3,
        }
    )

    random_day = pick_random_day(rows, rng)
    day_rows = filter_day(rows, random_day)
    day_pm = [r["pm2.5"] for r in day_rows if r["pm2.5"] is not None]
    day_temp = [r["TEMP"] for r in day_rows if r["TEMP"] is not None]
    day_pres = [r["PRES"] for r in day_rows if r["PRES"] is not None]
    day_label = f"day {random_day}"
    
    avg_day_pm = mean(day_pm)
    questions_and_answers.append(
        {
            "question_text": f"What is the average PM2.5 level on {day_label}?",
            "answer": None if avg_day_pm is None else round(avg_day_pm, 1),
            "answer_generation_rule": f"Filter rows for {day_label} and compute the mean PM2.5.",
            "answer_instruction": "Return the average PM2.5 value rounded to one decimal place.",
            "cot_instruction": f"Extract all PM2.5 values for {day_label}. Compute the mean of non-missing PM2.5 values and round to one decimal place.",
            "question_id": "weather_6",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 88.4,
        }
    )

    random_day = pick_random_day(rows, rng)
    day_rows = filter_day(rows, random_day)
    day_pm = [r["pm2.5"] for r in day_rows if r["pm2.5"] is not None]
    day_temp = [r["TEMP"] for r in day_rows if r["TEMP"] is not None]
    day_pres = [r["PRES"] for r in day_rows if r["PRES"] is not None]
    day_label = f"day {random_day}"

    avg_day_temp = mean(day_temp)
    questions_and_answers.append(
        {
            "question_text": f"What is the average temperature (TEMP) on {day_label}?",
            "answer": None if avg_day_temp is None else round(avg_day_temp, 1),
            "answer_generation_rule": f"Filter rows for {day_label} and compute the mean TEMP.",
            "answer_instruction": "Return the average TEMP rounded to one decimal place.",
            "cot_instruction": "Extract all temperature (TEMP) values for {day_label}. Compute the mean of non-missing TEMP values and round to one decimal place.",
            "question_id": "weather_7",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 2.1,
        }
    )


    temp_2_4 = [
        r["TEMP"]
        for r in rows
        if r["TEMP"] is not None and r["hour"] in (14, 15, 16)
    ]
    avg_temp_2_4 = mean(temp_2_4)
    questions_and_answers.append(
        {
            "question_text": "What is the average temperature (TEMP) between 2–4 pm (inclusive)?",
            "answer": None if avg_temp_2_4 is None else round(avg_temp_2_4, 1),
            "answer_generation_rule": "Filter rows with hour 14, 15, or 16 and compute the mean TEMP.",
            "answer_instruction": "Return the average TEMP rounded to one decimal place.",
            "cot_instruction": "Extract all temperature (TEMP) readings at hours 14, 15, and 16 across days. Compute the mean TEMP and round to one decimal place.",
            "question_id": "weather_8",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 4.2,
        }
    )

    pm_9_11 = [
        r["pm2.5"]
        for r in rows
        if r["pm2.5"] is not None and r["hour"] in (9, 10, 11)
    ]
    avg_pm_9_11 = mean(pm_9_11)
    questions_and_answers.append(
        {
            "question_text": "What is the average PM2.5 level between 9–11 am (inclusive)?",
            "answer": None if avg_pm_9_11 is None else round(avg_pm_9_11, 1),
            "answer_generation_rule": "Filter rows with hour 9, 10, or 11 and compute the mean PM2.5.",
            "answer_instruction": "Return the average PM2.5 rounded to one decimal place.",
            "cot_instruction": "Extract PM2.5 readings at hours 9, 10, and 11 across days. Compute the mean and round to one decimal place.",
            "question_id": "weather_9",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 92.7,
        }
    )

    day_temp_sd = pstdev(day_temp) if day_temp else None
    questions_and_answers.append(
        {
            "question_text": f"What is the standard deviation of temperature (TEMP) on {day_label}?",
            "answer": None if day_temp_sd is None else round(day_temp_sd, 1),
            "answer_generation_rule": f"Filter rows for {day_label} and compute the population standard deviation of TEMP.",
            "answer_instruction": "Return the temperature standard deviation rounded to one decimal place.",
            "cot_instruction": "Filter rows for the specified day. Compute the population standard deviation of TEMP and round to one decimal place.",
            "question_id": "weather_10",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 8.3,
        }
    )

    return questions_and_answers


def process_directory(input_dir, output_dir, seed):
    rng = random.Random(seed)
    files = [f for f in os.listdir(input_dir) if f.endswith(".csv")]
    files.sort()

    os.makedirs(output_dir, exist_ok=True)
    for fname in files:
        path = os.path.join(input_dir, fname)
        rows = load_month_csv(path)
        month_id = os.path.splitext(fname)[0].replace("pm_", "")

        record = {
            "month_id": month_id,
            "qa_pairs": make_questions(rows, rng),
            "input_context": {
                "pm2.5": [r["pm2.5"] for r in rows],
                "temperature": [r["TEMP"] for r in rows],
            },
        }

        output_file = os.path.join(output_dir, f"{month_id}_qa.jsonl")
        with open(output_file, "w", encoding="utf-8") as f_out:
            f_out.write(json.dumps(record) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Generate monthly weather QA pairs for ICL testing.")
    parser.add_argument(
        "--input-dir",
        default="../data/weather_by_month",
        help="Directory containing monthly PM CSV files.",
    )
    parser.add_argument(
        "--output-dir",
        default="../data/weather_monthly_qa",
        help="Output directory for per-month JSONL files.",
    )
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    process_directory(args.input_dir, args.output_dir, args.seed)


if __name__ == "__main__":
    main()


'''
python generate_weather_qa.py \
  --input-dir ../data/weather_by_month \
  --output-dir ../data/weather_monthly_qa \
  --seed 42

'''
