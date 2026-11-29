from ai_core.rag.corpus import load_chunks
from ai_core.rag.lexical import tokenize
from ai_core.rag.retriever import DENSE_WEIGHT, retrieve, rrf
from ai_core.schemas import CancerType, Gender


def test_chunks_carry_contextual_header_and_metadata():
    chunk = next(c for c in load_chunks() if c.doc_id == "breast_uspstf_2024")
    assert chunk.text.startswith("USPSTF 2024") and chunk.meta["cancer_type"] == "breast"


def test_tokenize_folds_diacritics_and_adds_bigrams():
    tokens = tokenize("Chụp nhũ ảnh")
    assert "nhu" in tokens and "nhu_anh" in tokens


def test_rrf_rewards_agreement():
    fused = rrf([["a", "b"], ["b", "c"]])
    assert max(fused, key=fused.get) == "b"


def test_weighted_rrf_keeps_bm25_top1_that_vector_misses():
    # Lỗi đo được với k=60, trọng số ngang nhau: tài liệu đúng do BM25 xếp số 1 (vd. NCCN cho người mang BRCA) nhưng
    # embedding không tìm thấy bị các tài liệu "cả hai cùng thấy" đẩy xuống hạng 4 → rơi khỏi top-3.
    lexical, dense = ["nccn", "uspstf_1", "uspstf_2", "uspstf_3"], ["uspstf_1", "uspstf_2", "uspstf_3"]
    old = rrf([lexical, dense], k=60)
    assert sorted(old, key=lambda d: -old[d]).index("nccn") == 3
    fused = rrf([lexical, dense], weights=[1.0, DENSE_WEIGHT])
    assert sorted(fused, key=lambda d: -fused[d]).index("nccn") < 3


def test_lexical_retrieval_without_vector_store():
    # Đường của Copilot (bỏ bài giáo dục): không có vector store vẫn trả về guideline ung thư vú, khuyến nghị đứng đầu.
    result = retrieve("chụp nhũ ảnh bao lâu một lần", exclude_types={"patient_education"}, dense=False)
    metas = {c.doc_id: c.meta for c in load_chunks()}
    assert result.mode == "lexical"
    assert all(metas[s.doc_id]["cancer_type"] == "breast" for s in result.sources[:3])
    assert {"breast_uspstf_2024", "breast_moh_2025"} <= {s.doc_id for s in result.sources}
    # Thứ hạng cho người dân được khoá ở retrieval_cases.json (N01: top-1 phải là breast_uspstf_2024).


def test_metadata_filters():
    result = retrieve("tầm soát", gender=Gender.male, cancer_types={CancerType.prostate}, dense=False)
    metas = {c.doc_id: c.meta for c in load_chunks()}
    assert result.sources
    for source in result.sources:  # kiểm theo metadata: kho có thể thêm tài liệu tuyến tiền liệt mới
        assert metas[source.doc_id]["cancer_type"] in {"prostate", "other"}
        assert metas[source.doc_id]["gender"] in {"male", "any"}


def test_dense_failure_degrades_to_lexical(monkeypatch, tmp_path):
    from ai_core.config import settings

    monkeypatch.setattr(settings, "vector_store_dir", tmp_path)
    result = retrieve("nội soi đại tràng", dense=True)
    assert result.dense_status == "unavailable" and result.mode == "lexical" and result.sources


def test_bm25_index_is_cached_per_filter_pool_and_results_unchanged():
    from ai_core.rag import retriever as r
    from ai_core.rag.lexical import BM25

    r.reset_caches()
    first = retrieve("nội soi đại tràng mỗi 10 năm", gender=Gender.male, dense=False)
    assert len(r._bm25_cache) == 1
    second = retrieve("nội soi đại tràng mỗi 10 năm", gender=Gender.male, dense=False)
    assert len(r._bm25_cache) == 1  # cùng bộ lọc → dùng lại chỉ mục
    assert [s.model_dump() for s in first.sources] == [s.model_dump() for s in second.sources]
    retrieve("nội soi đại tràng mỗi 10 năm", gender=Gender.female, dense=False)
    assert len(r._bm25_cache) == 2  # bộ lọc khác → chỉ mục riêng

    # Đối chiếu với BM25 dựng mới hoàn toàn: điểm phải giống hệt
    pool = [c for c in load_chunks() if r._matches(c, Gender.male, None, None)]
    fresh = BM25([tokenize(c.text) for c in pool]).scores(tokenize("nội soi đại tràng"))
    assert r._bm25_for(pool).scores(tokenize("nội soi đại tràng")) == fresh


def test_bm25_cache_key_changes_when_chunk_text_changes():
    from dataclasses import replace

    from ai_core.rag import retriever as r

    r.reset_caches()
    pool = list(load_chunks())[:3]
    original = r._bm25_for(pool)
    edited = [replace(pool[0], text=pool[0].text + " thay đổi"), *pool[1:]]
    assert r._bm25_for(edited) is not original
    assert r._bm25_for(pool) is original


def test_bm25_cache_is_bounded():
    from ai_core.rag import retriever as r

    r.reset_caches()
    chunks = list(load_chunks())
    for i in range(r.BM25_CACHE_SIZE + 5):
        r._bm25_for(chunks[: (i % len(chunks)) + 1] + chunks[:1] * (i // len(chunks)))
    assert len(r._bm25_cache) <= r.BM25_CACHE_SIZE


def test_audience_and_risk_filters():
    all_docs = {c.doc_id: c.meta for c in load_chunks()}
    high = {d for d, m in all_docs.items() if m["risk_level"] == "high"}
    assert high, "kho cần có tài liệu nguy cơ cao để kiểm tra"
    result = retrieve("tầm soát ung thư gan phổi", risk_levels={"average", "elevated"}, dense=False)
    assert result.sources and not {s.doc_id for s in result.sources} & high
    patient_only = retrieve("tầm soát", audiences={"patient"}, k=50, dense=False)
    assert all(all_docs[s.doc_id].get("audience", "any") in {"patient", "any"} for s in patient_only.sources)
