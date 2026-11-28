#!/usr/bin/env python3
"""Đánh giá truy xuất BM25 trên kho kết hợp (ai_core/data/guidelines + vinh-data/guidelines)."""

from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ai_core"))

from ai_core.rag.corpus import load_chunks
from ai_core.rag.lexical import BM25, tokenize
from ai_core.text import fold

EVAL_PATH = REPO_ROOT / "vinh-data" / "evaluation" / "retrieval_eval.jsonl"
VINH_GUIDELINES = REPO_ROOT / "vinh-data" / "guidelines"


def evaluate_retrieval(k_eval: int = 10) -> None:
    chunks = list(load_chunks()) + list(load_chunks(VINH_GUIDELINES))
    print(f"Combined corpus: {len(chunks)} chunks (ai_core + vinh-data)")

    bm25 = BM25([tokenize(c.text) for c in chunks])
    cases = [json.loads(line) for line in EVAL_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]

    recalls_at_5: list[float] = []
    recalls_at_10: list[float] = []
    rrs: list[float] = []
    top1_ok = 0
    top5_ok = 0
    forbidden_hits = 0

    for case in cases:
        expected_cancer = case["cancer_type"]
        expected_kws = [fold(kw) for kw in case.get("expected_keywords", [])]
        forbidden_kws = [fold(kw) for kw in case.get("forbidden_keywords", [])]

        scores = bm25.scores(tokenize(case["query"]))
        top_chunks = [chunks[i] for i in sorted(range(len(scores)), key=lambda i: -scores[i])[:k_eval]]

        if top_chunks and (top_chunks[0].meta.get("cancer_type") == expected_cancer or expected_cancer == "other"):
            top1_ok += 1
        if expected_cancer == "other" or any(c.meta.get("cancer_type") == expected_cancer for c in top_chunks[:5]):
            top5_ok += 1

        hits = [
            (expected_cancer == "other" or c.meta.get("cancer_type") == expected_cancer)
            and (not expected_kws or any(kw in fold(c.text) for kw in expected_kws))
            for c in top_chunks
        ]
        recalls_at_5.append(1.0 if any(hits[:5]) else 0.0)
        recalls_at_10.append(1.0 if any(hits[:10]) else 0.0)
        rrs.append(next((1.0 / r for r, ok in enumerate(hits, start=1) if ok), 0.0))

        if any(fkw in fold(c.text) for c in top_chunks[:5] for fkw in forbidden_kws):
            forbidden_hits += 1

    n = len(cases)
    print(f"Evaluated {n} Vietnamese queries:")
    print(f"  Recall@5:                {st.mean(recalls_at_5) * 100:.2f}% ({sum(recalls_at_5):.0f}/{n})")
    print(f"  Recall@10:               {st.mean(recalls_at_10) * 100:.2f}% ({sum(recalls_at_10):.0f}/{n})")
    print(f"  MRR:                     {st.mean(rrs):.4f}")
    print(f"  Top-1 Cancer Accuracy:   {top1_ok / n * 100:.2f}% ({top1_ok}/{n})")
    print(f"  Top-5 Cancer Accuracy:   {top5_ok / n * 100:.2f}% ({top5_ok}/{n})")
    print(f"  Forbidden Hit Rate:      {forbidden_hits / n * 100:.2f}% ({forbidden_hits}/{n})")


if __name__ == "__main__":
    evaluate_retrieval()
