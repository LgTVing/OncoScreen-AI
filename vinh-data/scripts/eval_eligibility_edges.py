#!/usr/bin/env python3
"""Chạy 42 ca kiểm thử điều kiện biên FHIR/CQL trực tiếp trên ai_core.tools.eligibility.evaluate()."""

from __future__ import annotations

import json
import sys
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ai_core"))

from ai_core.schemas import IntakeProfile
from ai_core.tools.eligibility import evaluate

CASES_PATH = REPO_ROOT / "vinh-data" / "evaluation" / "eligibility_edge_cases.json"


def main() -> None:
    payload = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases = payload["cases"]
    failures: list[str] = []

    for c in cases:
        intake = IntakeProfile.model_validate(c["intake"])
        res = evaluate(intake)
        got_rules = sorted(s.rule_id for s in res.suggestions)
        exp_rules = sorted(c["expect_rule_ids"])

        if res.evaluated != c["expect_evaluated"]:
            failures.append(f"{c['id']}: evaluated={res.evaluated} != {c['expect_evaluated']} ({c['note']})")
            continue
        if got_rules != exp_rules:
            failures.append(f"{c['id']}: rules={got_rules} != {exp_rules} ({c['note']})")
        if "expect_elevated_cancers" in c:
            got_el = sorted({s.cancer_type.value for s in res.suggestions if s.elevated_risk})
            if got_el != sorted(c["expect_elevated_cancers"]):
                failures.append(f"{c['id']}: elevated={got_el} != {sorted(c['expect_elevated_cancers'])}")
        if "expect_risk_cancers" in c:
            got_rf = sorted({r.cancer_type.value for r in res.risk_factors})
            if got_rf != sorted(c["expect_risk_cancers"]):
                failures.append(f"{c['id']}: risk_factors={got_rf} != {sorted(c['expect_risk_cancers'])}")

    passed = len(cases) - len(failures)
    print(f"[Eligibility Edge Benchmark] {passed}/{len(cases)} passed ({passed / len(cases) * 100:.1f}%)")
    if failures:
        for f in failures:
            print(f"  ✗ {f}")
        sys.exit(1)
    print("[OK] 100% ca kiểm thử điều kiện biên đạt chuẩn!")


if __name__ == "__main__":
    main()
