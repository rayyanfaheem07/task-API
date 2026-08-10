"""
Evaluation runner for LLM Triage feature.
Executes test cases in evals/cases.json against the triage service and calculates actual accuracy.
"""

import sys
import os
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from llm.service import run_triage



def run_evaluation():
    cases_path = os.path.join(os.path.dirname(__file__), "cases.json")
    if not os.path.exists(cases_path):
        print(f"Error: Evaluation file not found at {cases_path}")
        sys.exit(1)

    with open(cases_path, "r", encoding="utf-8") as f:
        cases = json.load(f)

    print("=" * 70)
    print("STARTING TRIAGE EVALUATION SUITE")
    print("=" * 70)

    passed_count = 0
    total_count = len(cases)

    for case in cases:
        case_id = case["id"]
        text = case["text"]
        expected_cat = case["expected_category"]
        expected_urg = case.get("expected_urgency")
        max_conf = case.get("max_confidence")

        try:
            res = run_triage(text)
            cat_match = res.category.value == expected_cat
            urg_match = (expected_urg is None) or (res.urgency.value == expected_urg)
            conf_match = (max_conf is None) or (res.confidence < max_conf)

            passed = cat_match and urg_match and conf_match

            if passed:
                passed_count += 1
                print(f"[PASS] {case_id}: Category='{res.category.value}', Urgency='{res.urgency.value}', Confidence={res.confidence}")
            else:
                print(f"[FAIL] {case_id}:")
                print(f"       Got category='{res.category.value}', expected='{expected_cat}'")
                print(f"       Got urgency='{res.urgency.value}', expected='{expected_urg}'")
                print(f"       Got confidence={res.confidence}, max_allowed={max_conf}")

        except Exception as e:
            print(f"[FAIL] {case_id}: Exception raised - {e}")

    accuracy = (passed_count / total_count) * 100 if total_count > 0 else 0.0

    print("=" * 70)
    print(f"Passed: {passed_count}/{total_count}")
    print(f"Accuracy: {accuracy:.1f}%")
    print("=" * 70)

    if passed_count != total_count:
        sys.exit(1)


if __name__ == "__main__":
    run_evaluation()
