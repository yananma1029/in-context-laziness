#!/usr/bin/env python3
import argparse
import json
import math
import random
import zipfile
from datetime import datetime, timedelta
from xml.etree import ElementTree as ET


BASE_DATE = datetime(1899, 12, 30)
ROUND_DECIMALS = 6


def excel_serial_to_date(serial):
    return (BASE_DATE + timedelta(days=serial)).date()


def read_istanbul_stock_exchange(path):
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            ns = {"a": root.tag.split("}")[0].strip("{")}
            for si in root.findall("a:si", ns):
                texts = [t.text or "" for t in si.findall(".//a:t", ns)]
                shared.append("".join(texts))
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        ns = {"a": sheet.tag.split("}")[0].strip("{")}
        rows = sheet.findall("a:sheetData/a:row", ns)

        def cell_value(c):
            t = c.get("t")
            v = c.find("a:v", ns)
            if v is None:
                return ""
            val = v.text or ""
            if t == "s":
                return shared[int(val)]
            return val

        raw_rows = []
        for r in rows:
            cells = {}
            for c in r.findall("a:c", ns):
                cells[c.get("r")] = cell_value(c)
            raw_rows.append((int(r.get("r")), cells))

    header_row = None
    for row_idx, cells in raw_rows:
        if cells.get(f"A{row_idx}") == "date":
            header_row = row_idx
            break
    if header_row is None:
        raise RuntimeError("Failed to locate header row with 'date'.")

    headers = [
        "date",
        "ISE_TL",
        "ISE_USD",
        "SP",
        "DAX",
        "FTSE",
        "NIKKEI",
        "BOVESPA",
        "EU",
        "EM",
    ]

    data = []
    for row_idx, cells in raw_rows:
        if row_idx <= header_row:
            continue
        row = {}
        for i, col in enumerate("ABCDEFGHIJ"):
            key = headers[i]
            row[key] = cells.get(f"{col}{row_idx}", "")
        if not row.get("date"):
            continue
        parsed = {"date": excel_serial_to_date(int(float(row["date"])))}
        for k, v in row.items():
            if k == "date":
                continue
            parsed[k] = float(v) if v != "" else None
        data.append(parsed)

    return data


def mean(values):
    return sum(values) / len(values)


def stdev(values):
    if len(values) < 2:
        return 0.0
    mu = mean(values)
    var = sum((x - mu) ** 2 for x in values) / (len(values) - 1)
    return math.sqrt(var)


def pearson_corr(x, y):
    if len(x) < 2:
        return 0.0
    mx = mean(x)
    my = mean(y)
    cov = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    if sx == 0 or sy == 0:
        return 0.0
    return cov / (sx * sy)


def cumulative_return(returns):
    total = 1.0
    for r in returns:
        total *= (1.0 + r)
    return total - 1.0


def max_drawdown(returns):
    total = 1.0
    peak = 1.0
    mdd = 0.0
    for r in returns:
        total *= (1.0 + r)
        if total > peak:
            peak = total
        dd = (total / peak) - 1.0
        if dd < mdd:
            mdd = dd
    return mdd


def rolling_mean_max(dates, values, window):
    if len(values) < window:
        return None
    best_idx = None
    best_mean = None
    for i in range(window - 1, len(values)):
        window_vals = values[i - window + 1 : i + 1]
        mu = mean(window_vals)
        if best_mean is None or mu > best_mean:
            best_mean = mu
            best_idx = i
    end_date = dates[best_idx]
    start_date = dates[best_idx - window + 1]
    return start_date, end_date, best_mean


def slice_window(data, start_idx, end_idx):
    window = data[start_idx:end_idx + 1]
    dates = [r["date"] for r in window]
    return window, dates


def random_window(data, min_len, max_len, rng):
    length = rng.randint(min_len, max_len)
    start_idx = rng.randint(0, len(data) - length)
    end_idx = start_idx + length - 1
    return start_idx, end_idx


def format_date(d):
    return d.strftime("%Y-%m-%d")


def round_value(value):
    return round(value, ROUND_DECIMALS)


def example_date():
    return "2010-05-12"


def window_label(start_date, end_date):
    return f"{format_date(start_date)} to {format_date(end_date)}"


def make_questions(data, num_questions, seed, min_len, max_len):
    rng = random.Random(seed)
    col_names = ["ISE_TL", "ISE_USD", "SP", "DAX", "FTSE", "NIKKEI", "BOVESPA", "EU", "EM"]

    def get_series(window, col_name):
        return [r[col_name] for r in window]

    items = []
    question_funcs = []

    def q_mean_sd_min_max():
        start_idx, end_idx = random_window(data, min_len, max_len, rng)
        window, dates = slice_window(data, start_idx, end_idx)
        col = rng.choice(col_names)
        values = get_series(window, col)
        mu = mean(values)
        sd = stdev(values)
        max_val = max(values)
        min_val = min(values)
        max_date = dates[values.index(max_val)]
        min_date = dates[values.index(min_val)]
        q = (
            f"From {window_label(dates[0], dates[-1])}, "
            f"what are the mean, standard deviation, maximum, and minimum daily returns of {col}? "
            "Also provide the dates of the max and min."
        )
        a = {
            "mean": round_value(mu),
            "sd": round_value(sd),
            "max": round_value(max_val),
            "max_date": format_date(max_date),
            "min": round_value(min_val),
            "min_date": format_date(min_date),
        }
        meta = {
            "answer_generation_rule": "Compute mean and standard deviation of the return series in the window. Find the max/min values and their dates.",
            "answer_instruction": (
                "Return a JSON object with keys mean, sd, max, max_date, min, min_date. "
                f"Round all numeric values to {ROUND_DECIMALS} decimals and format dates as YYYY-MM-DD."
            ),
            "answer_type": "json",
            "metric": "custom",
            "example_answer": {
                "mean": 0.001234,
                "sd": 0.012345,
                "max": 0.034567,
                "max_date": example_date(),
                "min": -0.045678,
                "min_date": "2010-06-18",
            },
        }
        return q, a, meta

    def q_cum_excess():
        start_idx, end_idx = random_window(data, min_len, max_len, rng)
        window, dates = slice_window(data, start_idx, end_idx)
        a_col = rng.choice(col_names)
        b_col = rng.choice([c for c in col_names if c != a_col])
        a_ret = cumulative_return(get_series(window, a_col))
        b_ret = cumulative_return(get_series(window, b_col))
        q = (
            f"From {window_label(dates[0], dates[-1])}, "
            f"what is the cumulative excess return of {a_col} over {b_col}?"
        )
        a = {
            "cum_return_a": round_value(a_ret),
            "cum_return_b": round_value(b_ret),
            "excess": round_value(a_ret - b_ret),
        }
        meta = {
            "answer_generation_rule": "Compute cumulative return for each series by multiplying (1 + r) across the window, then subtract to get excess.",
            "answer_instruction": (
                "Return a JSON object with keys cum_return_a, cum_return_b, excess. "
                f"Round all numeric values to {ROUND_DECIMALS} decimals."
            ),
            "answer_type": "json",
            "metric": "custom",
            "example_answer": {"cum_return_a": 0.056789, "cum_return_b": 0.043210, "excess": 0.013579},
        }
        return q, a, meta

    def q_corr():
        start_idx, end_idx = random_window(data, min_len, max_len, rng)
        window, dates = slice_window(data, start_idx, end_idx)
        a_col = rng.choice(col_names)
        b_col = rng.choice([c for c in col_names if c != a_col])
        corr = pearson_corr(get_series(window, a_col), get_series(window, b_col))
        q = (
            f"{window_label(dates[0], dates[-1])}, "
            f"what is the correlation between {a_col} and {b_col}?"
        )
        a = round_value(corr)
        meta = {
            "answer_generation_rule": "Compute Pearson correlation between the two return series in the window.",
            "answer_instruction": f"Return the correlation as a float rounded to {ROUND_DECIMALS} decimals.",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": 0.123456,
        }
        return q, a, meta

    def q_drawdown():
        start_idx, end_idx = random_window(data, min_len, max_len, rng)
        window, dates = slice_window(data, start_idx, end_idx)
        col = rng.choice(col_names)
        mdd = max_drawdown(get_series(window, col))
        q = (
            f"In {window_label(dates[0], dates[-1])}, "
            f"what is the maximum drawdown of {col}?"
        )
        a = round_value(mdd)
        meta = {
            "answer_generation_rule": "Compute cumulative returns and track the worst peak-to-trough decline.",
            "answer_instruction": f"Return the maximum drawdown as a float rounded to {ROUND_DECIMALS} decimals.",
            "answer_type": "float",
            "metric": "MAE",
            "example_answer": -0.234567,
        }
        return q, a, meta

    def q_positive_ratio():
        start_idx, end_idx = random_window(data, min_len, max_len, rng)
        window, dates = slice_window(data, start_idx, end_idx)
        col = rng.choice(col_names)
        values = get_series(window, col)
        pos_days = sum(1 for v in values if v > 0)
        ratio = pos_days / len(values)
        q = (
            f"{window_label(dates[0], dates[-1])}, "
            f"what fraction of days does {col} have positive returns?"
        )
        a = {
            "positive_days": pos_days,
            "total_days": len(values),
            "ratio": round_value(ratio),
        }
        meta = {
            "answer_generation_rule": "Count days with return > 0 and divide by total days.",
            "answer_instruction": (
                "Return a JSON object with keys positive_days, total_days, ratio. "
                f"Round ratio to {ROUND_DECIMALS} decimals."
            ),
            "answer_type": "json",
            "metric": "custom",
            "example_answer": {"positive_days": 18, "total_days": 30, "ratio": 0.6},
        }
        return q, a, meta

    def q_divergence():
        start_idx, end_idx = random_window(data, min_len, max_len, rng)
        window, dates = slice_window(data, start_idx, end_idx)
        a_col = rng.choice(col_names)
        b_col = rng.choice([c for c in col_names if c != a_col])
        a_vals = get_series(window, a_col)
        b_vals = get_series(window, b_col)
        count = sum(1 for a, b in zip(a_vals, b_vals) if a > 0 and b < 0)
        q = (
            f"{window_label(dates[0], dates[-1])}, "
            f"how many days is {a_col} up while {b_col} is down?"
        )
        a = {"count": count, "total_days": len(a_vals)}
        meta = {
            "answer_generation_rule": "Count days where series A > 0 and series B < 0.",
            "answer_instruction": "Return a JSON object with keys count and total_days.",
            "answer_type": "json",
            "metric": "custom",
            "example_answer": {"count": 7, "total_days": 42},
        }
        return q, a, meta

    def q_rolling_mean():
        roll_window = 20
        start_idx, end_idx = random_window(data, max(roll_window, min_len), max_len, rng)
        window, dates = slice_window(data, start_idx, end_idx)
        col = rng.choice(col_names)
        values = get_series(window, col)
        result = rolling_mean_max(dates, values, roll_window)
        if result is None:
            return None
        start_date, end_date, mu = result
        q = (
            f"Within {window_label(dates[0], dates[-1])}, "
            f"which {roll_window}-day window has the highest rolling mean for {col}?"
        )
        a = {
            "start_date": format_date(start_date),
            "end_date": format_date(end_date),
            "mean": round_value(mu),
        }
        meta = {
            "answer_generation_rule": f"Compute rolling {roll_window}-day mean and select the maximum.",
            "answer_instruction": (
                "Return a JSON object with keys start_date, end_date, mean. "
                f"Round mean to {ROUND_DECIMALS} decimals and format dates as YYYY-MM-DD."
            ),
            "answer_type": "json",
            "metric": "custom",
            "example_answer": {"start_date": example_date(), "end_date": "2010-06-10", "mean": 0.002345},
        }
        return q, a, meta

    question_funcs = [
        q_mean_sd_min_max,
        q_cum_excess,
        q_corr,
        q_drawdown,
        q_positive_ratio,
        q_divergence,
        q_rolling_mean,
    ]

    for _ in range(num_questions):
        func = rng.choice(question_funcs)
        result = func()
        if result is None:
            continue
        q, a, meta = result
        items.append(
            {
                "question_text": q,
                "answer": a,
                "answer_generation_rule": meta["answer_generation_rule"],
                "answer_instruction": meta["answer_instruction"],
                "answer_type": meta["answer_type"],
                "metric": meta["metric"],
                "example_answer": meta["example_answer"],
            }
        )

    return items


def main():
    parser = argparse.ArgumentParser(description="Generate ground-truth stock Q/A from Istanbul dataset.")
    parser.add_argument("--data", default="in-context-laziness/data/istanbul_stock_exchange.xlsx")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--num", type=int, default=10)
    parser.add_argument("--min-window", type=int, default=20)
    parser.add_argument("--max-window", type=int, default=60)
    parser.add_argument("--output", default="in-context-laziness/data/stock_ground_truth.json")
    args = parser.parse_args()

    data = read_istanbul_stock_exchange(args.data)
    items = make_questions(data, args.num, args.seed, args.min_window, args.max_window)

    payload = {
        "seed": args.seed,
        "count": len(items),
        "data_range": {
            "start": format_date(data[0]["date"]),
            "end": format_date(data[-1]["date"]),
        },
        "questions_and_answers": items,
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=True, indent=2)


if __name__ == "__main__":
    main()
