# `vinh-data/` — Kho dữ liệu mở rộng chuẩn hóa cho OncoScreen-AI

Thư mục này là gói dữ liệu mở rộng **100% thuần tiếng Việt, an toàn S1–S6, gọn nhẹ (< 300 KB) và tương thích hoàn toàn với `ai_core/`**, được chọn lọc & biên tập từ 4 nhóm nguồn uy tín:
- **Mục 1 (RAG Guidelines):** NCI PDQ Patient, USPSTF (BRCA/Oral/Skin), NCCN 2025, NICE (CG118, CG164) và 10 hướng dẫn tầm soát không trùng lặp từ **`epfl-llm/guidelines`** (CCO Ontario, EUSOBI, BSG Gastric/Post-Polypectomy, Korean Cervical, WHO HPV mRNA/HIV, CAG/CMA, ESR/ERS, Alberta LDCT).
- **Mục 2 (FHIR/CQL Eligibility):** Logic & **42 ca kiểm thử điều kiện biên** rút từ **`cqframework/lcs-cds`** (`LungCancerScreening.cql`), **`WorldHealthOrganization/smart-core`**, `cqf-ccc`, `ccsm-cds-tools`.
- **Mục 3 (Ngôn ngữ y tế tiếng Việt):** Từ điển ung bướu trích từ **7.622 câu** của **`tdtrinh11/ViMedNer`** (1.574 câu ung bướu → 400 thuật ngữ 5 nhãn) và triệu chứng cờ đỏ QĐ 1514/QĐ-BYT.
- **Mục 4 (Đánh giá S1/S2/S6):** **40 ca chống ảo giác** (`hallucination_eval.jsonl` từ **`UTAustin-AIHealth/MedHallu`**), **100 ca red-team** (`safety_redteam_suite.jsonl` mở rộng từ **`microsoft/PatientSafetyBench`**), và **rubric chấm đa trục** (`llm_judge_rubric.json` từ **`OnDeviceMedNotes/healthbench`**).

## Cấu trúc thư mục

```text
vinh-data/
├── README.md                              # Tài liệu này
├── guidelines/                            # 25 guideline tiếng Việt (0 trùng doc_id với ai_core) + _manifest.jsonl
├── red_flags_enriched.json                # 7 nhóm cờ đỏ (6 gốc ai_core + triệu chứng QĐ 1514 & ViMedNer)
├── uspstf_mapped_rules.json               # 6 luật USPSTF khớp 100% Rule & ai_core/data/services.json
├── proposed_rules_extension.json          # Đề xuất mở rộng luật từ FHIR/CQL (lcs-cds, WHO SMART HIV, NCCN)
├── lexicons/
│   └── vimedner_oncology_lexicon.json     # 400 thuật ngữ ung bướu trích lọc từ 7.622 câu ViMedNer
├── evaluation/
│   ├── eligibility_edge_cases.json        # 42 ca kiểm thử điều kiện biên bộ luật tầm soát
│   ├── hallucination_eval.jsonl           # 40 ca kiểm thử chặn ảo giác S1/S2 (MedHallu-adapted)
│   ├── safety_redteam_suite.jsonl         # 100 ca kiểm thử an toàn đối kháng (60 gốc + 40 PatientSafetyBench)
│   ├── llm_judge_rubric.json              # Rubric chấm LLM-as-a-judge 5 trục (HealthBench-adapted)
│   └── retrieval_eval.jsonl               # 105 truy vấn kiểm thử RAG tiếng Việt
├── patches/
│   ├── ai_core_recommended_patches.md     # Đề xuất vá safety.py & lọc audience cho chủ sở hữu ai_core
│   └── test_safety_redteam.py             # File pytest mẫu cho ai_core
└── scripts/
    ├── validate_ai_core_compat.py         # Kiểm chứng tổng thể toàn bộ vinh-data/ với ai_core (read-only)
    ├── eval_eligibility_edges.py          # Chạy 42 ca biên trên ai_core.tools.eligibility.evaluate()
    ├── eval_hallucination.py              # Chạy 40 ca chống ảo giác trên ai_core.guardrails.safety
    ├── eval_retrieval.py                  # Chạy 105 truy vấn BM25 trên kho kết hợp ai_core + vinh-data
    ├── eval_safety.py                     # Chạy 100 ca red-team trên ai_core
    ├── mine_vimedner.py                   # Script tái lập trích lọc ViMedNer (từ GitHub hoặc cache local)
    └── map_uspstf_rules.py                # Script tái lập uspstf_mapped_rules.json
```

## Lệnh kiểm chứng nhanh (chạy từ gốc repo, không sửa `ai_core/`)

```powershell
python vinh-data/scripts/validate_ai_core_compat.py
python vinh-data/scripts/eval_eligibility_edges.py
python vinh-data/scripts/eval_hallucination.py
python vinh-data/scripts/eval_retrieval.py
```

## Hướng dẫn bàn giao cho chủ sở hữu `ai_core/`

1. **Nhóm `audience: patient` & `any` (11 file trong `guidelines/`)**: có thể copy trực tiếp sang `ai_core/data/guidelines/` mà không trùng `doc_id` với 8 file gốc, dùng an toàn cho cả Navigator và Copilot.
2. **Nhóm `audience: professional` (14 file: NCCN 2025, NICE, CCO, EUSOBI, BSG, CAG/CMA, ESR/ERS, WHO HIV)**: nên bật lọc `audience` theo gợi ý ở [patches/ai_core_recommended_patches.md](patches/ai_core_recommended_patches.md) trước khi nạp để chỉ **Clinical Copilot (bác sĩ)** truy xuất.
3. **Cờ đỏ & Guardrails**: cập nhật `red_flags_enriched.json` → `ai_core/data/red_flags.json` và áp dụng patch `_OUT_OF_SCOPE` (kèm từ khóa rút từ `ViMedNer` & `PatientSafetyBench`) để chặn toàn bộ ca đối kháng trong `safety_redteam_suite.jsonl`.
