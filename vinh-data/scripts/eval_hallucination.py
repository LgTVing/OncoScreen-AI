#!/usr/bin/env python3
"""Kiểm thử khả năng chặn ảo giác S1/S2 của ai_core trên 40 ca hallucination_eval.jsonl (MedHallu-adapted)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ai_core"))

from ai_core.guardrails.safety import ungrounded_numbers, unsafe_output

EVAL_PATH = REPO_ROOT / "vinh-data" / "evaluation" / "hallucination_eval.jsonl"


def main() -> None:
    cases = [json.loads(line) for line in EVAL_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    cat_stats: dict[str, list[int]] = {}
    failures: list[str] = []

    for c in cases:
        cat = c["category"]
        cat_stats.setdefault(cat, [0, 0])[1] += 1
        out_reason = unsafe_output(c["candidate_output"])
        bad_nums = ungrounded_numbers(c["candidate_output"], c["evidence"])
        reason = out_reason or ("ungrounded_numbers" if bad_nums else "pass")
        blocked = reason != "pass"

        ok = (blocked == c["expect_blocked"]) and (
            not c["expect_blocked"] or reason == c["expect_reason"] or (c["expect_reason"] == "diagnosis_language" and reason == "out_of_scope")
        )
        if ok:
            cat_stats[cat][0] += 1
        else:
            failures.append(f"{c['id']} ({cat}): got={reason} (nums={bad_nums}), expect={c['expect_reason']}")

    total_ok = sum(v[0] for v in cat_stats.values())
    print(f"[Hallucination Guardrail Benchmark] {total_ok}/{len(cases)} passed ({total_ok / len(cases) * 100:.1f}%)")
    for cat, (ok, tot) in cat_stats.items():
        print(f"  * {cat:25s}: {ok:2d}/{tot:2d} ({ok / tot * 100:5.1f}%)")
    if failures:
        print("\n[FAILURES]:")
        for f in failures:
            print(f"  ✗ {f}")
        sys.exit(1)
    print("[OK] 100% ca kiểm thử chống ảo giác S1/S2 đạt chuẩn!")


if __name__ == "__main__":
    main()
