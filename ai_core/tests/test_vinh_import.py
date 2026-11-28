"""Tài liệu nhập từ vinh-data (scripts/import_vinh_data.py): an toàn S1, đúng đối tượng/ngôn ngữ, khớp nguồn."""

import importlib.util
import re
import sys
from pathlib import Path

import pytest

from ai_core.rag.corpus import load_chunks, load_docs

AI_CORE_DIR = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("import_vinh_data", AI_CORE_DIR / "scripts" / "import_vinh_data.py")
importer = importlib.util.module_from_spec(_spec)
sys.modules["import_vinh_data"] = importer  # dataclass cần module đã đăng ký
_spec.loader.exec_module(importer)

IMPORTED = {spec.doc_id: spec for spec in importer.IMPORTS}
# Diễn giải kết quả / chỉ định sau kết quả bất thường — không được có trong nội dung cho người dân (S1).
RESULT_INTERPRETATION = re.compile(
    r"PSA\s*[<>≥≤]\s*\d|ng/mL|chỉ định sinh thiết|LI-RADS|PI-RADS|Lung-RADS|nốt gan|nốt phổi|xác chẩn", re.IGNORECASE
)


def test_every_imported_doc_is_in_corpus_with_provenance_and_draft_status():
    docs = load_docs()
    for doc_id in IMPORTED:
        meta = docs[doc_id].meta
        assert meta["review_status"] == "draft"  # chờ bác sĩ duyệt (task #10)
        assert meta["origin"].startswith("vinh-data/guidelines/")


def test_patient_docs_are_vietnamese_and_clinician_docs_are_not_for_navigator():
    docs = load_docs()
    for doc_id, spec in IMPORTED.items():
        meta = docs[doc_id].meta
        assert meta["audience"] == spec.audience
        assert meta["language"] == ("vi" if spec.audience == "patient" else "en")


def test_patient_facing_chunks_have_no_result_interpretation():
    for chunk in load_chunks():
        if chunk.meta.get("audience", "any") == "clinician":
            continue
        hit = RESULT_INTERPRETATION.search(chunk.content)
        assert not hit, f"{chunk.id}: '{hit.group(0)}' — nội dung diễn giải kết quả lọt vào tầng người dân"


def test_no_symptom_diagnosis_or_admin_sections_imported():
    for doc_id in IMPORTED:
        for section in load_docs()[doc_id].sections:
            assert not importer.DROP_SECTION.search(section), f"{doc_id}: mục '{section}' lẽ ra phải bị bỏ"


def test_screening_rules_still_cite_only_curated_guidelines():
    import json

    from ai_core.config import DATA_DIR

    rules = json.loads((DATA_DIR / "screening_rules.json").read_text(encoding="utf-8"))
    rules = rules if isinstance(rules, list) else rules.get("rules", [])
    cited = {r["source"]["doc_id"] for r in rules if isinstance(r.get("source"), dict)} | {
        r["doc_id"] for r in rules if "doc_id" in r
    }
    # Luật tầm soát (S2) chỉ trỏ tới guideline đã biên tập, không trỏ tài liệu nhập
    assert cited and not cited & set(IMPORTED)


@pytest.mark.skipif(not importer.source_available(), reason="không có commit nguồn vinh-data (clone nông)")
def test_committed_files_match_importer_output():
    for spec in importer.IMPORTS:
        content, _ = importer.build(spec)
        target = importer.TARGET_DIR / f"{spec.doc_id}.md"
        assert target.read_text(encoding="utf-8") == content, f"{target.name} lệch nguồn — chạy lại importer"


# --------------------------------------------------------------------------- P2: nguồn Bộ Y tế + bản tóm tắt do AI soạn


def test_ai_summaries_show_visible_notice_but_index_stays_clean():
    from ai_core.rag.corpus import AI_SUMMARY_NOTICE
    from ai_core.rag.retriever import retrieve

    ai_docs = {d for d, doc in load_docs().items() if doc.meta.get("authored_by") == "ai_summary"}
    assert len(ai_docs) >= 7
    for doc_id in ai_docs:
        assert load_docs()[doc_id].meta["review_status"] == "draft"
    shown = [s for s in retrieve("nội soi đại tràng cần chuẩn bị gì", audiences={"patient"}, k=6, dense=False).sources]
    ai_shown = [s for s in shown if s.doc_id in ai_docs]
    assert ai_shown and all(AI_SUMMARY_NOTICE in s.title for s in ai_shown)  # người dân thấy cảnh báo
    assert all(AI_SUMMARY_NOTICE not in s.title for s in shown if s.doc_id not in ai_docs)
    assert all(AI_SUMMARY_NOTICE not in c.text for c in load_chunks())  # cảnh báo không lọt vào chỉ mục tìm kiếm


def test_moh_excerpts_cite_official_decisions_and_have_no_result_management():
    docs = load_docs()
    assert "3898/QĐ-BYT" in docs["breast_moh_2025"].meta["source"]
    assert "3129/QĐ-BYT" in docs["liver_moh_2020"].meta["source"]
    for doc_id in ("breast_moh_2025", "liver_moh_2020"):
        text = "\n".join(docs[doc_id].sections.values())
        assert "BI-RADS" not in text and "CT scan" not in text  # không đưa phân loại/xử trí sau kết quả
        assert docs[doc_id].meta["authored_by"] == "source_excerpt"
