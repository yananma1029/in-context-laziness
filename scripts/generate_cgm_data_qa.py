import json
import numpy as np
from datetime import datetime
from datetime import timedelta
from preprocess_data import preprocess_data as prepdata
from preprocess_data import format_time_info
import fire
import os
import re
import random

# 7-day data

def generate_questions_and_answers(patient_data):
    """Generate questions and calculate ground truth answers."""
    
    ################## Overall Statistics over 30 Days ####################
    bg_values = patient_data["bg_mgdl"]
    bg_time = [i * 5 for i in range(len(bg_values))] # The data were sampled every 5 mins

    # Basic statistics
    avg_glucose = np.mean(bg_values)
    max_glucose = np.max(bg_values)
    min_glucose = np.min(bg_values)
    
    max_glucose_time = format_time_info(np.argmax(bg_values) * 5) # Example: (day, time) (1, '01:40')
    max_glucose_time_minutes = np.argmax(bg_values) * 5  # Convert to timestamp in minutes
    std_glucose = np.std(bg_values)
    
    # Target range calculations
    in_range = [70 <= bg <= 180 for bg in bg_values]
    time_in_range_minutes = sum(in_range) * 5
    time_in_range_hours = time_in_range_minutes / 60
    time_in_range_percentage = (sum(in_range) / len(bg_values)) * 100  

    above_range = [bg > 180 for bg in bg_values]
    print(sum(above_range))
    time_above_range_minutes = sum(above_range) * 5
    time_above_range_hours = time_above_range_minutes / 60
    time_above_range_percentage = (sum(above_range) / len(bg_values)) * 100

    below_range = [bg < 70 for bg in bg_values]
    time_below_range_minutes = sum(below_range) * 5
    time_below_range_hours = time_below_range_minutes / 60
    time_below_range_percentage = (sum(below_range) / len(bg_values)) * 100
    
    # Hypoglycemic/hyperglycemic events
    hypo_events = 0
    hyper_events = 0
    in_hypo = False
    in_hyper = False
    
    for bg in bg_values:
        if bg < 70 and not in_hypo:
            in_hypo = True
            hypo_events += 1
        elif bg >= 70 and in_hypo:
            in_hypo = False
            
        if bg > 180 and not in_hyper:
            in_hyper = True
            hyper_events += 1
        elif bg <= 180 and in_hyper:
            in_hyper = False
    
    # Glucose fluctuations

    glucose_rates = [(bg_values[i] - bg_values[i-1]) / 5 for i in range(1, len(bg_values))]
    rapid_fluctuations = [abs(rate) > 2 for rate in glucose_rates]
    has_rapid_fluctuations = any(rapid_fluctuations)


    ################ Daily Statitics ###################
    daily_bg = {}
    samples_per_day = 24 * 12  # 288 samples per day (every 5 minutes)
    num_days = len(bg_values) // samples_per_day

    morning_sds = []
    afternoon_sds = []
    evening_sds = []

    for day in range(1, num_days + 1):
        start_idx = (day - 1) * samples_per_day
        end_idx = min(day * samples_per_day, len(bg_values))
        day_bg_values = bg_values[start_idx:end_idx]
        morning_values = day_bg_values[72:144]     # 6:00–12:00
        afternoon_values = day_bg_values[144:216]   # 12:00–18:00
        evening_values = day_bg_values[216:288]  # 18:00-24:00

        if len(day_bg_values) == 0:
            continue
            
        # Calculate daily statistics
        day_mean = np.mean(day_bg_values)
        day_max = np.max(day_bg_values)
        day_min = np.min(day_bg_values)
        day_std = np.std(day_bg_values)
        day_cv = (day_std / day_mean) * 100 if day_mean != 0 else 0  # Coefficient of variation

        morning_sd = np.std(morning_values)
        afternoon_sd = np.std(afternoon_values)
        evening_sd = np.std(evening_values)
        morning_sds.append(morning_sd)
        afternoon_sds.append(afternoon_sd)
        evening_sds.append(evening_sd)
        
        # Peak time within the day (in minutes from start of day)
        peak_idx_in_day = np.argmax(day_bg_values)
        peak_idx_global = start_idx + peak_idx_in_day
        peak_time_minutes = peak_idx_global * 5

        # Convert to hours and minutes within a 24h day
        peak_hours = (peak_time_minutes // 60) % 24
        peak_mins = peak_time_minutes % 60
        peak_time_str = f"{peak_hours:02d}:{peak_mins:02d}"
        
        # Time in range for this day
        day_in_range = [70 <= bg <= 180 for bg in day_bg_values]
        day_tir_minutes = sum(day_in_range) * 5
        day_tir_hours = day_tir_minutes / 60
        day_tir_percentage = (sum(day_in_range) / len(day_bg_values)) * 100
        
        # Hypoglycemic and hyperglycemic events for this day
        day_hypo_events = 0
        day_hyper_events = 0
        in_hypo = False
        in_hyper = False
        
        for bg in day_bg_values:
            if bg < 70 and not in_hypo:
                in_hypo = True
                day_hypo_events += 1
            elif bg >= 70 and in_hypo:
                in_hypo = False
                
            if bg > 180 and not in_hyper:
                in_hyper = True
                day_hyper_events += 1
            elif bg <= 180 and in_hyper:
                in_hyper = False
        
        # Rapid fluctuations for this day
        glucose_rates = [day_bg_values[i] - day_bg_values[i - 1] for i in range(1, len(day_bg_values))]
        rapid_fluctuations = [abs(rate) > 2 for rate in glucose_rates]
        has_rapid_fluctuations = any(rapid_fluctuations)

        # Store daily statistics
        daily_bg[f"day{day}"] = {
            "bg": day_bg_values,
            "mean": round(day_mean, 1),
            "max": round(day_max, 1),
            "min": round(day_min, 1),
            "std": round(day_std, 1),
            "cv": round(day_cv, 1),
            "morning_sd": morning_sd,
            "afternoon_sd": afternoon_sd,
            "peak_time": peak_time_str,
            "peak_time_minutes": peak_time_minutes,  # Add timestamp version
            "peak_value": round(day_max, 1),
            "time_in_range_minutes": day_tir_minutes,
            "time_in_range_hours": round(day_tir_hours, 1),
            "time_in_range_percentage": round(day_tir_percentage, 1),
            "hypo_events": day_hypo_events,
            "hyper_events": day_hyper_events,
            "has_rapid_fluctuations": has_rapid_fluctuations,
        }

    
    # meal-related calculations per day
    carb_events = patient_data["carb_events"]
    meal_responses = {}
    for meal in carb_events:
        day = int(meal['day'])
        meal_type = meal['meal_type']
        meal_time = meal["time"]
        meal_index = int(meal_time // 5)  # Convert from minutes to index
        carbs = meal['carbs']

        # Skip if meal time is outside data range
        if meal_index >= len(bg_values):
            continue

        baseline = bg_values[meal_index]
        post_meal_window = min(180 // 5, len(bg_values) - meal_index - 1)  # 36 time steps = 3 hours

        if post_meal_window <= 0:
            continue

        post_meal_bg = bg_values[meal_index +1 : meal_index + post_meal_window + 1]

        if len(post_meal_bg) > 1:
            peak_index = np.argmax(post_meal_bg)
            peak = post_meal_bg[peak_index]
            peak_time = int((meal_time // 5 + peak_index) * 5) # convert from steps to minutes
            peak_time_str = format_time_info(peak_time)

            # Time to return to baseline after peak
            time_to_baseline = None
            for i in range(peak_index + 1, len(post_meal_bg)):
                if post_meal_bg[i] <= baseline * 1.1:  # within 10% of baseline
                    time_to_baseline = (i - peak_index) * 5
                    break


            # Initial rise rate (first 30 min)
            initial_window_steps = min(30 // 5, len(post_meal_bg) - 1)  # 6 steps
            initial_rise = post_meal_bg[initial_window_steps] - baseline
            rise_rate = initial_rise / 30  # mg/dL per minute

            day_key = f"day{day}"
            if day_key not in meal_responses:
                meal_responses[day_key] = {}

            if meal_type not in meal_responses[day_key]:
                meal_responses[day_key][meal_type] = {
                    "carbs": carbs,
                    "baseline": baseline,
                    "peak": peak,
                    "peak_time": peak_time_str,
                    "peak_time_minutes": peak_time,  # Add timestamp version
                    "time_to_baseline_min": time_to_baseline,
                    "rise_rate_per_min": round(rise_rate, 1),
                    "spike": round((peak - baseline),1),
                }

            # Track max spike for the day
            spike = peak - baseline
            curr_max = meal_responses[day_key].get("max_spike", -1)
            if spike > curr_max:
                meal_responses[day_key]["max_spike"] = spike
                meal_responses[day_key]["max_spike_meal"] = meal_type

            # meal_responses[day_key]["max_spike_response"] = meal_responses[day_key][meal_type]

    # activities-related calculations per day
    exercise_responses = {}
    exercise_events = patient_data["exercise_events"]

    for ex in exercise_events:
        day = int(ex["day"])
        exercise_type = ex["exercise_type"]
        start_time = ex["time"]
        duration = ex["duration"]
        end_time = start_time + duration
        start_index = int(start_time // 5)
        end_index = int(end_time // 5)


        # Baseline before exercise
        baseline = bg_values[start_index]

        # During exercise
        during_bg = bg_values[start_index : end_index]
        min_during = np.min(during_bg)
        max_during = np.max(during_bg) 
        mean_during = np.mean(during_bg)

        # Post-exercise window 90 mins
        post_window_len = min(180 // 5, len(bg_values) - end_index - 1)
        post_bg = bg_values[end_index + 1: end_index + post_window_len + 1]
        post_peak = np.max(post_bg)
        post_nadir = np.min(post_bg)
        post_mean = np.mean(post_bg)
        post_sd = np.std(post_bg)
        post_cv = round((post_sd / post_mean) * 100, 2)
        post_nadir_idx = np.argmin(post_bg)
        time_to_lowest_post_exercise = post_nadir_idx * 5  # assuming 5-minute sampling


        # Rate of change (over exercise duration)
        if len(during_bg) > 1:
            rate_of_change = round(((during_bg[-1] - baseline) / duration),1)
        else:
            rate_of_change = 0


        # Time to return to baseline post-exercise compared to pre-exercise baseline
        time_to_baseline = None
        for i, val in enumerate(post_bg):
            if abs(val - baseline) <= baseline * 0.1:  # within 10%
                time_to_baseline = i * 5  # minutes
                break

        # Time formatting
        start_day, start_time_str = format_time_info(start_time)
        day_key = f"day{day}"

        exercise_responses[day_key] = {
            "baseline": baseline,
            "min_during": min_during,
            "max_during": max_during,
            "mean_during": mean_during,
            "rate_of_change": rate_of_change,
            "post_peak": post_peak,
            "post_nadir": post_nadir,
            "post_mean": post_mean,
            "post_cv": post_cv,
            "max_drop": baseline-post_nadir,
            "start_time": start_time_str,
            "start_time_minutes": start_time,  # Add timestamp version
            "duration_min": duration,
            "time_to_baseline_min": time_to_baseline,
            "time_to_lowest_post_exercise": time_to_lowest_post_exercise,
            "day": day,
            "exercise_type": exercise_type,
        }


    questions_and_answers = []
    
    # Quantitative Calculation Questions
    questions_and_answers.append({
        "question_text": "What was the patient's average blood glucose level?",
        "answer": round(avg_glucose, 1),
        "answer_generation_rule": "Calculate the mean of all blood glucose values.",
        "answer_instruction": "Return the average of all blood glucose values, rounded to one decimal place.",
        "cot_instruction": "Compute the mean of all glucose readings; round to one decimal.",
        "answer_type": "float",
        "metric": "MAE",
        "example_answer": 80.5,
    })

    questions_and_answers.append({
        "question_text": "When did the patient experience their highest blood glucose peak?",
        "answer": max_glucose_time_minutes,
        "answer_generation_rule": "Find the index of the maximum glucose value and convert to time in minutes.",
        "answer_instruction": "Return the time of the fisrt highest glucose reading as minutes from start of monitoring period.",
        "cot_instruction": "Scan all glucose readings to identify the maximum value. Locate the index of its first occurrence and multiply by 5 to convert to minutes, and report the corresponding minutes.",
        "answer_type": "int",
        "metric": "MAE",
        "example_answer": 860
    })

    questions_and_answers.append({
        "question_text": "What was the standard deviation of the patient's glucose levels?",
        "answer": round(std_glucose, 1),
        "answer_generation_rule": "Calculate the standard deviation of all blood glucose values.",
        "answer_instruction": "Return the standard deviation of glucose values, rounded to one decimal place",
        "cot_instruction": "Compute the standard deviation of all glucose readings; round to one decimal.",
        "answer_type": "float",
        "metric": "MAE",
        "example_answer": 2.0
    })

    questions_and_answers.append({
        "question_text": "How many hours did the patient spend in the target range (70-180 mg/dL)?",
        "answer": round(time_in_range_hours, 1),
        "answer_generation_rule": "Count minutes where glucose values are between 70-180 mg/dL, then convert to hours.",
        "answer_instruction": "Report the total hours spent with glucose in the 70–180 mg/dL range, rounded to one decimal place",
        "cot_instruction": "Count the number of glucose readings between 70 and 180 mg/dL (inclusive), multiply by 5 to get minutes, then convert to hours and round to one decimal.",
        "answer_type": "float",
        "metric": "MAE",
        "example_answer": 5.5
    })

    questions_and_answers.append({
        "question_text": "What's the time-in-range percentage for this patient?",
        "answer": round(time_in_range_percentage, 1),
        "answer_generation_rule": "Divide time in range (70-180 mg/dL) by total time, multiply by 100.",
        "answer_instruction": "Return the percentage of time spent in 70–180 mg/dL range",
        "cot_instruction": "Calculate the proportion of glucose readings between 70 and 180 mg/dL (inclusive), multiply by 100 to get percentage, and round to one decimal place.",
        "answer_type": "float",
        "metric": "MAE",
        "example_answer": 36.0
    })

    # Temperal+Quantitative Calculation Questions
    random_day = random.randint(1, num_days)
    day_key = f"day{random_day}"

    day_in_week = (random_day - 1) % 7 + 1
    day_name = f"day {day_in_week}"

    questions_and_answers.append({
        "question_text": f"What was the average glucose reading between 2-4pm on {day_name}?",
        "answer": round(np.mean(daily_bg[day_key]["bg"][168:192]), 1),
        "answer_generation_rule": f"Filter readings for 2-4 pm on {day_name} and compute the mean.",
        "answer_instruction": f"Return the average glucose value for {day_name} between 2-4pm, rounded to one decimal place.",
        "cot_instruction": f"Extract glucose readings from 2-4 pm for {day_name}, compute the mean, and round to one decimal place.",
        "answer_type": "float",
        "metric": "MAE",
        "example_answer": 128.5
    })

    random_day = random.randint(1, num_days)
    day_key = f"day{random_day}"
    
    day_in_week = (random_day - 1) % 7 + 1
    day_name = f"day {day_in_week}"
    

    questions_and_answers.append({
        "question_text": f"What was the standard deviation of the patient’s glucose reading between 9-11am on {day_name}?",
        "answer": round(np.std(daily_bg[day_key]["bg"][108:132]), 1),
        "answer_generation_rule": f"Filter readings for 9-11 am on {day_name} and compute the standard deviation.",
        "answer_instruction": f"Return the standard deviation value for {day_name} between 9-11 am, rounded to one decimal place.",
        "cot_instruction": f"Extract glucose readings from 9-11 am for {day_name}, then compute the standard deviation, and round to one decimal",
        "answer_type": "float",
        "metric": "MAE",
        "example_answer": 2.0
    })

    # Meal-related questions
    random_day = random.randint(1, num_days)
    day_key = f"day{random_day}"
    
    day_in_week = (random_day - 1) % 7 + 1
    day_name = f"day {day_in_week}"

    questions_and_answers.append({
        "question_text": f"What was the peak glucose level after lunch on {day_name}?",
        "answer": round(meal_responses[day_key]['lunch']['peak'], 1),
        "answer_generation_rule": f"Find maximum glucose value in the post-lunch window (3 hours) on {day_name}.",
        "answer_instruction": f"Return the highest glucose value in the post-lunch window (3 hours) on {day_name} as a float with one decimal.",
        "cot_instruction": f"Identify the lunch timestamp on {day_name}. Extract all glucose readings within the 3-hour period following lunch. Determine the maximum glucose value in this window and round it to one decimal place.",
        "answer_type": "float",
        "metric": "MAE",
        "example_answer": 165.0
    })


    random_day = random.randint(1, num_days)
    day_key = f"day{random_day}"
    
    day_in_week = (random_day - 1) % 7 + 1
    day_name = f"day {day_in_week}"

    questions_and_answers.append({
        "question_text": f"What was the patient's average glucose level within 1 hour after reported exercise on {day_name}?",
        "answer": round(exercise_responses[day_key]['post_mean'], 1),
        "answer_generation_rule": f"Compute the average glucose value for the 60 minutes following the end of exercise on {day_name}.",
        "answer_instruction": f"On {day_name}, calculate the average glucose level within the 1-hour window starting immediately after exercise ends. Return the result as a float rounded to one decimal place.",
        "cot_instruction": f"Identify the exercise end time on {day_name}. Extract all glucose readings within the subsequent 1-hour window. Compute the mean glucose level and round to one decimal place.",
        "answer_type": "float",
        "metric": "MAE",
        "example_answer": 112.5
    })

    random_day = random.randint(1, num_days)
    day_key = f"day{random_day}"
    
    day_in_week = (random_day - 1) % 7 + 1
    day_name = f"day {day_in_week}"

    questions_and_answers.append({
        "question_text": f"What was the patient's average glucose level during reported exercise on {day_name}?",
        "answer": round(exercise_responses[day_key]['mean_during'], 1),
        "answer_generation_rule": f"Compute the average glucose value during exercise on {day_name}.",
        "answer_instruction": f"Return the average glucose level during exercise on {day_name}, as a float with one decimal.",
        "cot_instruction": f"Identify the exercise time interval on {day_name}. Extract all glucose readings that occur during this interval. Compute the mean glucose level and round to one decimal place.",
        "answer_type": "float",
        "metric": "MAE",
        "example_answer": 110.5
    })

    return questions_and_answers

def convert_np(obj):
    if isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj

def process_jsonl_file(input_file, output_file, include_patient_data=True):
    """
    Process JSONL file, generate questions and answers, write to output file.
    
    Args:
        input_file: Path to input JSONL file with glucose data
        output_file: Path to output JSONL file for questions and answers
        include_patient_data: If True, include the original patient data in the output
    """
    print(f"Processing {input_file} -> {output_file}")
    
    with open(input_file, 'r') as f_in, open(output_file, 'w') as f_out:
        line_count = 0
        processed_count = 0
        
        for line in f_in:
            line_count += 1
            try:
                patient_data = json.loads(line.strip())
                
                results = {
                    "patient_id": patient_data["patient_id"],
                    "qa_pairs": generate_questions_and_answers(patient_data)
                }

                for i, qa in enumerate(results["qa_pairs"]):
                    qa["question_id"] = f"pm_{i+1}"

                if include_patient_data:
                    keys_to_include = ['carb_events', 'insulin_events', 'exercise_events', 'bg_mgdl']
                    results["input_context"] = {k: patient_data.get(k) for k in keys_to_include}

                
                f_out.write(json.dumps(results, default=convert_np) + '\n')
                processed_count += 1
                
                if processed_count % 10 == 0:
                    print(f"Processed {processed_count} records...")
                
            except Exception as e:
                print(f"Error processing line {line_count}: {e}")
                import traceback
                traceback.print_exc()  # Added for better debugging
        
        print(f"Processing complete. Successfully processed {processed_count} of {line_count} records.")


def main(input_file=None, 
         output_file=None,
         include_patient_data=True):
    """
    Generate glucose-related questions and answers from patient data.
    
    Args:
        input_file: Path to input JSONL file containing glucose trace data
        output_file: Path to output JSONL file for questions and answers
        include_patient_data: Whether to include original patient data in output (default: True)
    """
    process_jsonl_file(input_file, output_file, include_patient_data)



if __name__ == "__main__":
    num_patients = 10
    scenario_name = "cgm"
    base_path = f"../data/{scenario_name}"
    output_path = f"../data/{scenario_name}"
    os.makedirs(output_path, exist_ok=True)

    for num in range(num_patients):
        patient_id = f"Patient_{num}"
        input_file = os.path.join(base_path, f"{patient_id}_simulation_data.jsonl")
        output_file = os.path.join(output_path, f"{patient_id}_questions_answers.jsonl")
        main(input_file, output_file, include_patient_data=True)