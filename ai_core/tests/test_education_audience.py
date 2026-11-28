"""Trang giáo dục cho người dân không được hiển thị tài liệu chuyên môn (audience: clinician)."""

from ai_core.rag import corpus
from ai_core.schemas import CancerType
from ai_core.tools.education import get_education_content

_FM = (
    "---\ncancer_type: liver\nsource: {src}\nurl: https://x\ngender: any\nrisk_level: high\n"
    "language: {lang}\n{extra}---\n"
)


def test_education_excludes_clinician_documents(tmp_path, monkeypatch):
    gdir = tmp_path / "guidelines"
    gdir.mkdir()
    (gdir / "liver_vi_2025.md").write_text(
        _FM.format(src="Bản tiếng Việt", lang="vi", extra="") + "## A\nNội dung", "utf-8"
    )
    (gdir / "liver_pro_2025.md").write_text(
        _FM.format(src="Clinician PDQ", lang="en", extra="audience: clinician\n") + "## B\nEnglish text", "utf-8"
    )
    monkeypatch.setattr(corpus, "DATA_DIR", tmp_path)
    corpus.load_docs.cache_clear()
    corpus.load_chunks.cache_clear()
    try:
        content = get_education_content(CancerType.liver)
        assert [s.doc_id for s in content.sources] == ["liver_vi_2025"]
        assert "English text" not in content.body_md
    finally:
        corpus.load_docs.cache_clear()
        corpus.load_chunks.cache_clear()


def test_education_lists_general_guidance_before_high_risk_guidance():
    sources = [s.doc_id for s in get_education_content(CancerType.breast).sources]
    assert sources.index("breast_uspstf_2024") < sources.index("breast_nccn_2025_high_risk")
