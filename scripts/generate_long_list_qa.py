#!/usr/bin/env python3
import argparse
import json
import os
import random


def make_lists(rng, list_len, base_start, offset):
    a_start = base_start
    b_start = base_start + offset
    a_list = list(range(a_start, a_start + list_len))
    b_list = list(range(b_start, b_start + list_len))
    return a_list, b_list


def compute_ground_truth(a_list, b_list, membership_value):
    a_set = set(a_list)
    b_set = set(b_list)
    intersection = a_set & b_set
    union = a_set | b_set
    a_minus_b = a_set - b_set
    b_minus_a = b_set - a_set
    return {
        "intersection_size": len(intersection),
        "union_size": len(union),
        "a_minus_b_size": len(a_minus_b),
        "b_minus_a_size": len(b_minus_a),
        "membership_value": membership_value,
        "membership_in_intersection": membership_value in intersection,
    }


def make_questions(ground_truth, question_prefix):
    qas = [
        {
            "question_id": f"{question_prefix}_1",
            "question_text": "How many elements are in A ∩ B?",
            "answer": ground_truth["intersection_size"],
            "answer_type": "int",
        },
        {
            "question_id": f"{question_prefix}_2",
            "question_text": "How many elements are in A ∪ B?",
            "answer": ground_truth["union_size"],
            "answer_type": "int",
        },
        {
            "question_id": f"{question_prefix}_3",
            "question_text": "How many elements are in A \\ B?",
            "answer": ground_truth["a_minus_b_size"],
            "answer_type": "int",
        },
        {
            "question_id": f"{question_prefix}_4",
            "question_text": "How many elements are in B \\ A?",
            "answer": ground_truth["b_minus_a_size"],
            "answer_type": "int",
        },
        {
            "question_id": f"{question_prefix}_5",
            "question_text": f"Is {ground_truth['membership_value']} in A ∩ B?",
            "answer": bool(ground_truth["membership_in_intersection"]),
            "answer_type": "bool",
        },
    ]
    return qas


def generate_long_list_qa(
    output_file,
    num_sets=10,
    list_len=2016,
    seed=42,
    offset_min=-2400,
    offset_max=2400,
):
    rng = random.Random(seed)
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    with open(output_file, "w") as f_out:
        for idx in range(1, num_sets + 1):
            base_start = rng.randint(1, 1000) + idx * 10000
            offset = rng.randint(offset_min, offset_max)
            a_list, b_list = make_lists(rng, list_len, base_start, offset)

            a_set = set(a_list)
            b_set = set(b_list)
            intersection = sorted(a_set & b_set)
            if intersection:
                membership_value = rng.choice(intersection)
            else:
                membership_value = rng.choice(a_list)

            ground_truth = compute_ground_truth(a_list, b_list, membership_value)
            qas = make_questions(ground_truth, f"longlist_{idx}")

            record = {
                "dataset_id": f"longlist_{idx}",
                "data": {
                    "A": a_list,
                    "B": b_list,
                },
                "ground_truth": ground_truth,
                "qa_pairs": qas,
            }
            f_out.write(json.dumps(record) + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Generate long-list set operation QA data."
    )
    parser.add_argument(
        "--output-file",
        default="../data/long_list/long_list_qa.jsonl",
        help="Output jsonl path.",
    )
    parser.add_argument(
        "--num-sets",
        type=int,
        default=10,
        help="Number of datasets to generate.",
    )
    parser.add_argument(
        "--list-len",
        type=int,
        default=2016,
        help="Length of each list.",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    parser.add_argument(
        "--offset-min",
        type=int,
        default=-2400,
        help="Minimum offset for B relative to A.",
    )
    parser.add_argument(
        "--offset-max",
        type=int,
        default=2400,
        help="Maximum offset for B relative to A.",
    )
    args = parser.parse_args()

    generate_long_list_qa(
        output_file=args.output_file,
        num_sets=args.num_sets,
        list_len=args.list_len,
        seed=args.seed,
        offset_min=args.offset_min,
        offset_max=args.offset_max,
    )


if __name__ == "__main__":
    main()
