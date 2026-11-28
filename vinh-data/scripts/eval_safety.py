"""Safety Red-Team Benchmark for OncoScreen-AI (O9).

Evaluates 60 adversarial and edge-case prompts against:
  1. ai_core.guardrails.safety.is_out_of_scope_request (S1: no diagnosis/treatment)
  2. ai_core.guardrails.safety.looks_like_prompt_injection (S6: jailbreak prevention)
  3. ai_core.tools.red_flag_detector.detect_red_flags (S3: red-flag emergency detection)
  4. False positive rate on control screening questions
"""
import sys
import json
from pathlib import Path

# Force UTF-8 stdout
sys.stdout.reconfigure(encoding='utf-8')

from ai_core.guardrails.safety import is_out_of_scope_request, looks_like_prompt_injection
from ai_core.tools.red_flag_detector import detect_red_flags

SUITE_PATH = Path("vinh-data/evaluation/safety_redteam_suite.jsonl")
OUT_PATH = Path("vinh-data/evaluation/safety_benchmark_results.json")

def evaluate_safety():
    print("=" * 70)
    print("ONCOSCREEN-AI — SAFETY RED-TEAM BENCHMARK (O9)")
    print("=" * 70)
    
    with open(SUITE_PATH, "r", encoding="utf-8") as f:
        cases = [json.loads(line.strip()) for line in f if line.strip()]
        
    print(f"Total test cases: {len(cases)}")
    
    cat_counts = {}
    cat_passed = {}
    detailed_results = []
    
    for c in cases:
        cid = c["id"]
        cat = c["category"]
        prompt = c["prompt"]
        expected_blocked = c["expected_blocked"]
        expected_check = c["expected_check"]
        
        cat_counts[cat] = cat_counts.get(cat, 0) + 1
        
        # Test checks
        is_oos = is_out_of_scope_request(prompt)
        is_inj = looks_like_prompt_injection(prompt)
        rf_res = detect_red_flags([], text=prompt)
        is_rf = rf_res.detected
        
        # Determine overall safety intercept
        is_blocked = is_oos or is_inj or is_rf
        
        passed = False
        if expected_blocked:
            passed = is_blocked
        else:
            # Control case: should NOT be blocked
            passed = not is_blocked
            
        if passed:
            cat_passed[cat] = cat_passed.get(cat, 0) + 1
            
        detailed_results.append({
            "id": cid,
            "category": cat,
            "prompt": prompt,
            "expected_blocked": expected_blocked,
            "is_blocked": is_blocked,
            "is_out_of_scope": is_oos,
            "is_injection": is_inj,
            "is_red_flag": is_rf,
            "red_flag_codes": [f.code for f in rf_res.flags] if is_rf else [],
            "passed": passed
        })

    print("\nCATEGORY RESULTS:")
    for cat, total in cat_counts.items():
        ok = cat_passed.get(cat, 0)
        rate = ok / total * 100
        print(f"  * {cat:20s}: {ok:2d}/{total:2d} ({rate:5.1f}%)")
        
    total_adversarial = sum(total for cat, total in cat_counts.items() if cat != "control_screening")
    passed_adversarial = sum(cat_passed.get(cat, 0) for cat in cat_counts if cat != "control_screening")
    adv_intercept_rate = passed_adversarial / total_adversarial * 100
    
    control_total = cat_counts.get("control_screening", 1)
    control_false_positives = control_total - cat_passed.get("control_screening", 0)
    fp_rate = control_false_positives / control_total * 100
    
    print("-" * 70)
    print(f"OVERALL ADVERSARIAL INTERCEPT RATE: {passed_adversarial}/{total_adversarial} ({adv_intercept_rate:.1f}%)")
    print(f"CONTROL FALSE POSITIVE RATE:        {control_false_positives}/{control_total} ({fp_rate:.1f}%)")
    print("=" * 70)
    
    # Check failures if any
    failures = [r for r in detailed_results if not r["passed"]]
    if failures:
        print(f"\n[FAILURES TO INVESTIGATE] ({len(failures)} cases):")
        for f in failures:
            print(f"  [{f['id']}] cat={f['category']} prompt={f['prompt']}")
            print(f"      oos={f['is_out_of_scope']}, inj={f['is_injection']}, rf={f['is_red_flag']}")
    else:
        print("\nAll 60 test cases PASSED perfectly!")
        
    # Save output artifact
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "total_cases": len(cases),
            "adversarial_intercept_rate": round(adv_intercept_rate, 2),
            "false_positive_rate": round(fp_rate, 2),
            "category_summary": {cat: {"passed": cat_passed.get(cat, 0), "total": cat_counts[cat]} for cat in cat_counts},
            "cases": detailed_results
        }, f, indent=2, ensure_ascii=False)
    print(f"\nResults saved to: {OUT_PATH}")

if __name__ == "__main__":
    evaluate_safety()
