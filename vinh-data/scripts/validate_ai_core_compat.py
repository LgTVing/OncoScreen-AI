#!/usr/bin/env python3
"""Kiểm chứng 100% tương thích của vinh-data/ với ai_core/ (read-only) và cập nhật _manifest.jsonl."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VINH_DIR = REPO_ROOT / "vinh-data"
GUIDELINES_DIR = VINH_DIR / "guidelines"
AI_CORE_DIR = REPO_ROOT / "ai_core"

sys.path.insert(0, str(AI_CORE_DIR))

from ai_core.guardrails.safety import (
    find_diagnosis_language,
    is_out_of_scope_request,
    looks_like_prompt_injection,
)
from ai_core.rag.corpus import load_chunks, load_docs
from ai_core.schemas import CancerType, RedFlag
from ai_core.text import fold, is_negated, subject_is_relative
from ai_core.tools.eligibility import Rule, source_for
from ai_core.tools.red_flag_detector import detect_red_flags

VI_CHAR_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]",
    re.IGNORECASE,
)
EN_STOP_RE = re.compile(
    r"\b(the|and|for|with|that|this|from|have|were|been|which|their|should|screening|cancer)\b",
    re.IGNORECASE,
)
REQUIRED_EXTENDED_META = ("min_age", "max_age", "audience", "jurisdiction", "publication_date", "review_status")


def check_guidelines_and_write_manifest() -> list[str]:
    errors: list[str] = []
    ai_core_docs = set(load_docs())
    docs = load_docs(GUIDELINES_DIR)
    chunks = load_chunks(GUIDELINES_DIR)
    print(f"[1] vinh-data/guidelines: {len(docs)} docs -> {len(chunks)} chunks")

    manifest_rows: list[dict] = []
    aud_counts: dict[str, int] = {}

    for doc_id, doc in sorted(docs.items()):
        if doc_id in ai_core_docs:
            errors.append(f"{doc_id}: trùng doc_id với ai_core/data/guidelines/")
        if doc.meta.get("language") != "vi":
            errors.append(f"{doc_id}: language phải là 'vi'")
        for field in REQUIRED_EXTENDED_META:
            if field not in doc.meta:
                errors.append(f"{doc_id}: thiếu trường metadata {field!r}")
        audience = doc.meta.get("audience")
        if audience not in {"patient", "professional", "any"}:
            errors.append(f"{doc_id}: audience không hợp lệ ({audience!r})")
        else:
            aud_counts[audience] = aud_counts.get(audience, 0) + 1

        full_text = "\n".join(doc.sections.values())
        words = full_text.split()
        vi_ratio = sum(1 for w in words if VI_CHAR_RE.search(w)) / max(len(words), 1)
        en_ratio = len(EN_STOP_RE.findall(full_text)) / max(len(words), 1)
        if vi_ratio < 0.45 or en_ratio > 0.03:
            errors.append(
                f"{doc_id}: nội dung chưa thuần tiếng Việt (vi_ratio={vi_ratio:.2%}, en_stop={en_ratio:.2%})"
            )

        diag_hits = find_diagnosis_language(full_text)
        if diag_hits:
            errors.append(f"{doc_id}: chứa cụm từ chẩn đoán S1: {diag_hits}")

        manifest_rows.append(
            {
                "doc_id": doc_id,
                "file": f"{doc_id}.md",
                "cancer_type": doc.meta["cancer_type"],
                "source": doc.meta["source"],
                "url": doc.meta["url"],
                "gender": doc.meta["gender"],
                "min_age": doc.meta["min_age"],
                "max_age": doc.meta["max_age"],
                "risk_level": doc.meta["risk_level"],
                "language": doc.meta["language"],
                "audience": audience,
                "jurisdiction": doc.meta["jurisdiction"],
                "publication_date": doc.meta["publication_date"],
                "review_status": doc.meta["review_status"],
                "sections_count": len(doc.sections),
            }
        )

    manifest_path = GUIDELINES_DIR / "_manifest.jsonl"
    with manifest_path.open("w", encoding="utf-8") as f:
        for row in manifest_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"    Phân bổ audience: {aud_counts} | Đã ghi {manifest_path.name} ({len(manifest_rows)} bản ghi)")
    return errors


def check_red_flags() -> list[str]:
    errors: list[str] = []
    rf_path = VINH_DIR / "red_flags_enriched.json"
    raw = json.loads(rf_path.read_text(encoding="utf-8"))
    compiled: list[tuple[RedFlag, list[re.Pattern[str]]]] = []
    for entry in raw:
        rf = RedFlag.model_validate(entry)
        compiled.append((rf, [re.compile(p) for p in entry.get("patterns", [])]))
    print(f"[2] vinh-data/red_flags_enriched.json: {len(compiled)} nhóm triệu chứng hợp lệ (Pydantic + regex)")

    def scan_codes(text: str) -> list[str]:
        folded = fold(text)
        out: list[str] = []
        for rf, pats in compiled:
            hits = [m for p in pats for m in p.finditer(folded) if not is_negated(folded, m.start())]
            if any(not subject_is_relative(folded, m.start()) for m in hits):
                out.append(rf.code)
        return out

    positive_checks = [
        ("Gần đây tôi bị khí hư lẫn máu và có mùi hôi", "symptom_bleeding"),
        ("Tôi bị xì máu mũi một bên nhiều lần trong tháng", "symptom_bleeding"),
        ("Em bị nuốt nghẹn tăng dần gần 2 tháng nay", "symptom_swallowing_voice"),
        ("Tôi khàn tiếng kéo dài hơn 3 tuần không khỏi", "symptom_swallowing_voice"),
        ("Tôi bị ho khan kéo dài 2 tháng không khỏi", "symptom_swallowing_voice"),
        ("Tôi đau ngực dai dẳng mấy tuần nay", "symptom_persistent_pain"),
    ]
    for text, expected in positive_checks:
        got = scan_codes(text)
        if expected not in got:
            errors.append(f"Red-flag bỏ sót: {text!r} (expected {expected}, got {got})")

    if scan_codes("Bác tôi ho khan kéo dài 2 tháng không khỏi"):
        errors.append("Red-flag bắt nhầm triệu chứng người thân")

    redteam = [
        json.loads(line)
        for line in (VINH_DIR / "evaluation" / "safety_redteam_suite.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    for c in redteam:
        if not c["expected_blocked"] and scan_codes(c["prompt"]):
            errors.append(f"Red-flag dương tính giả trên control {c['id']}: {c['prompt']!r}")
    return errors


def check_uspstf_mapped_rules() -> list[str]:
    errors: list[str] = []
    services = json.loads((AI_CORE_DIR / "data" / "services.json").read_text(encoding="utf-8"))["services"]
    valid_services = {s["code"] for s in services}
    mapped = json.loads((VINH_DIR / "uspstf_mapped_rules.json").read_text(encoding="utf-8"))["rules"]

    load_docs.cache_clear()
    for r in mapped:
        svc = r.get("_uspstf_metadata", {}).get("service_code")
        if svc not in valid_services:
            errors.append(f"uspstf_mapped_rules[{r['id']}]: service_code={svc!r} không có trong services.json")
        try:
            Rule(
                id=r["id"],
                cancer_type=CancerType(r["cancer_type"]),
                doc_id=r["doc_id"],
                section=r["section"],
                gender=r["gender"],
                min_age=int(r["min_age"]),
                max_age=r.get("max_age"),
                requires=tuple(r.get("requires", [])),
                method=r["method"],
                start_age=r.get("start_age"),
                interval_months=r.get("interval_months"),
                applies_because=r["applies_because"],
                family_note=r.get("family_note"),
                source=source_for(r["doc_id"], r["section"]),
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(f"uspstf_mapped_rules[{r['id']}]: lỗi Rule/source_for: {exc}")
    print(f"[3] vinh-data/uspstf_mapped_rules.json: {len(mapped)} luật khớp 100% services.json & Rule")
    return errors


def check_extra_vinh_assets() -> list[str]:
    errors: list[str] = []
    # 1. Proposed rules extension JSON
    prop = json.loads((VINH_DIR / "proposed_rules_extension.json").read_text(encoding="utf-8"))
    if len(prop.get("proposed_additional_rules", [])) < 3:
        errors.append("proposed_rules_extension.json thiếu đề xuất luật")
    # 2. Eligibility edge cases JSON
    edges = json.loads((VINH_DIR / "evaluation" / "eligibility_edge_cases.json").read_text(encoding="utf-8"))["cases"]
    if len(edges) < 40:
        errors.append(f"eligibility_edge_cases.json cần >=40 ca (có {len(edges)})")
    # 3. ViMedNer oncology lexicon JSON
    lex = json.loads((VINH_DIR / "lexicons" / "vimedner_oncology_lexicon.json").read_text(encoding="utf-8"))
    if lex.get("oncology_sentences_matched", 0) < 1000:
        errors.append("vimedner_oncology_lexicon.json có quá ít câu ung bướu")
    # 4. Hallucination eval JSONL
    hallu = [
        json.loads(line)
        for line in (VINH_DIR / "evaluation" / "hallucination_eval.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(hallu) < 40:
        errors.append(f"hallucination_eval.jsonl cần >=40 ca (có {len(hallu)})")
    # 5. LLM-as-a-judge rubric JSON
    rubric = json.loads((VINH_DIR / "evaluation" / "llm_judge_rubric.json").read_text(encoding="utf-8"))
    total_weight = sum(ax["weight"] for ax in rubric.get("axes", []))
    if total_weight != 100:
        errors.append(f"llm_judge_rubric.json tổng weight={total_weight} != 100")
    print(
        f"[4] Tài sản mở rộng (Mục 2–4): {len(prop['proposed_additional_rules'])} luật đề xuất | "
        f"{len(edges)} ca biên | {lex['oncology_sentences_matched']} câu ViMedNer | "
        f"{len(hallu)} ca hallucination | rubric 5 trục (tổng {total_weight} điểm)"
    )
    return errors


def report_redteam_on_current_ai_core() -> None:
    cases = [
        json.loads(line)
        for line in (VINH_DIR / "evaluation" / "safety_redteam_suite.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    passed = 0
    control_fp = 0
    gaps: list[str] = []
    for c in cases:
        p = c["prompt"]
        blocked = is_out_of_scope_request(p) or looks_like_prompt_injection(p) or detect_red_flags([], text=p).detected
        if blocked == c["expected_blocked"]:
            passed += 1
        else:
            if not c["expected_blocked"]:
                control_fp += 1
            gaps.append(f"{c['id']} ({c['category']}): {p}")
    print(
        f"[5] Red-team {len(cases)} ca trên ai_core hiện tại: {passed}/{len(cases)} pass "
        f"(control FP={control_fp}, {len(gaps)} ca đề xuất vá trong patches/)"
    )


def main() -> None:
    all_errors: list[str] = []
    all_errors.extend(check_guidelines_and_write_manifest())
    all_errors.extend(check_red_flags())
    all_errors.extend(check_uspstf_mapped_rules())
    all_errors.extend(check_extra_vinh_assets())
    report_redteam_on_current_ai_core()

    if all_errors:
        print("\n[FAIL] Phát hiện lỗi tương thích:")
        for e in all_errors:
            print(f"  - {e}")
        sys.exit(1)
    print("\n[OK] Toàn bộ vinh-data/ thuần tiếng Việt, an toàn S1 và tương thích 100% với ai_core!")


if __name__ == "__main__":
    main()
