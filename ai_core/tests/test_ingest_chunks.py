from pathlib import Path

import pytest

from ai_core.rag.corpus import chunk_markdown, validate_metadata


def test_long_section_splits_with_source_metadata():
    body = "## Khuyến nghị\n" + " ".join(f"term-{index}" for index in range(900))
    chunks = chunk_markdown("breast_source_2024", {"source": "Nguồn chính thức"}, body)
    assert len(chunks) == 3
    assert [chunk_id for chunk_id, _, _ in chunks] == [
        "breast_source_2024::0",
        "breast_source_2024::1",
        "breast_source_2024::2",
    ]
    assert all(metadata["doc_id"] == "breast_source_2024" for _, _, metadata in chunks)
    assert all(metadata["section"] == "Khuyến nghị" for _, _, metadata in chunks)


def test_ingest_requires_provenance_metadata():
    with pytest.raises(ValueError, match="thiếu metadata"):
        validate_metadata(Path("missing.md"), {"cancer_type": "breast"})


_META = {"cancer_type": "breast", "source": "S", "url": "u", "gender": "female", "risk_level": "high", "language": "vi"}


def test_audience_must_be_known():
    with pytest.raises(ValueError, match="audience"):
        validate_metadata(Path("x.md"), {**_META, "audience": "public"})


def test_non_vietnamese_document_must_be_clinician_only():
    # Nội dung cho người dân phải bằng tiếng Việt (CLAUDE.md); tài liệu tiếng Anh chỉ cho Copilot.
    with pytest.raises(ValueError, match="clinician"):
        validate_metadata(Path("x.md"), {**_META, "language": "en"})
    with pytest.raises(ValueError, match="clinician"):
        validate_metadata(Path("x.md"), {**_META, "language": "en", "audience": "patient"})
    assert (
        validate_metadata(Path("x.md"), {**_META, "language": "en", "audience": "clinician"})["audience"] == "clinician"
    )
