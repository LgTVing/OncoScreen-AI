# 08 — Kho dữ liệu tri thức: hiện trạng & kế hoạch tích hợp

> Rà soát ngày 28/11/2026 trên `main` (`86b8ac4`). Quy tắc thu thập/chuẩn hoá: [`ai_core/data/guidelines/README.md`](../ai_core/data/guidelines/README.md).

Repo có **hai** nơi chứa dữ liệu. Chỉ `ai_core/data/` được hệ thống dùng; `vinh-data/` (PR #11) mới là kho thu thập, **chưa có code nào đọc**.

## 1. `ai_core/data/` — đang chạy trong hệ thống

| Thành phần | Số lượng | Vai trò |
|---|---|---|
| `guidelines/*.md` | 8 bản tóm tắt tiếng Việt: vú (USPSTF 2024), cổ tử cung (USPSTF 2018, WHO 2021), đại trực tràng (USPSTF 2021), phổi (USPSTF 2021), tuyến tiền liệt (USPSTF 2018), gan (AASLD 2023), tổng quan (WHO 2022) | RAG + nguồn cho mọi gợi ý. Đủ frontmatter (`min_age`, `max_age`, `jurisdiction`, `publication_date`, `review_status`) |
| `screening_rules.json` | 8 luật (vú 40–74, CTC 21–29 / 30–65, ĐTT 45–75, phổi 50–80 + 20 gói-năm, PSA 55–69 trao đổi, gan nguy cơ cao 6 tháng, viêm gan chưa xơ gan → chuyên khoa) | Eligibility engine; mỗi luật trỏ `doc_id` + `section` |
| `red_flags.json` | 6 nhóm: khối u, chảy máu bất thường, sụt cân, đau kéo dài, thay đổi đại tiện, vàng da | Ngắt luồng trước LLM |
| `questionnaire.json` | 14 câu, có `depends_on` | Bảng hỏi nhanh |
| `services.json` | 9 dịch vụ mô phỏng | Đặt lịch, triage |
| `eval/navigator_cases.json` | 40 ca golden set | Eval (MockAgent: 40/40) |

**Đánh giá:** đủ để demo end-to-end cho 6 loại ung thư. Hạn chế: tất cả `review_status: draft` (chưa có bác sĩ rà), chưa có hướng
dẫn tầm soát của Bộ Y tế, golden set nhỏ và chưa có bác sĩ gán nhãn.

## 2. `vinh-data/` — đã thu thập, chưa tích hợp

| Thành phần | Nội dung | Đánh giá |
|---|---|---|
| `guidelines/*.md` + `_manifest.jsonl` | 76 file = 38 cặp `-en`/`-vn`: NCI PDQ (21), USPSTF (8), NCCN (5), Bộ Y tế QĐ 1514 (4), NICE (2). Loader của AI Core đọc được: **76 tài liệu, 703 chunk** | Có giá trị nhưng cần lọc + sửa (mục 3) |
| `guidelines/_archive_v1/` | 34 file cũ | Nhiều tài liệu lạc đề: u tuyến yên, chống thải ghép gan, nút động mạch tuyến tiền liệt, khâu eo cổ tử cung… → bỏ |
| `raw_data/**/source.yaml` + HTML/JSONL | Xuất xứ: 13 NCI (public domain), 8 USPSTF (U.S. Government Work), 7 "NCCN" (thực chất từ dataset Hugging Face `MedGUIDE-MCQA-8K`) | Tốt cho USPSTF/NCI; NCCN cần xem mục 3 |
| `_data_soytehcm_…ung_buou….pdf` + `.md` | QĐ 1514/QĐ-BYT (2020) "Hướng dẫn chẩn đoán và điều trị một số bệnh ung bướu" — PDF 13 MB + Markdown ~30.000 dòng | Tài liệu **chẩn đoán & điều trị**, không phải tầm soát |
| `clinical_diagnosis_knowledge_base.{json,jsonl,md}`, `gemini_…`, `claude_opus_…` | Trích mục "Triệu chứng lâm sàng" của 61–69 bệnh từ QĐ 1514, có ICD-10 | Bản `gemini_…` **trùng y hệt** bản gốc; bản `claude_opus_…` là phiên bản khác (61 bệnh). Tên file cho thấy trích bằng LLM → phải đối chiếu PDF |
| `uspstf_mapped_rules.json` + `scripts/map_uspstf_rules.py` | 6 luật USPSTF | Trùng tham số với 6 luật đã có trong `screening_rules.json` (thiếu 2 luật gan) → không thêm gì mới |
| `evaluation/nccn_screening_eval_suite.jsonl` | 490 câu trắc nghiệm: nốt phổi/NSCLC (336), giám sát HCC bằng AFP + siêu âm (84), giám sát ĐTT bằng CEA (70) | Toàn bộ là **xử trí sau khi có kết quả** → ngoài phạm vi cả Navigator lẫn Copilot |

## 3. Vấn đề cần xử lý trước khi dùng

**Chặn (vi phạm ràng buộc an toàn hoặc pháp lý):**
1. **Nội dung ngoài phạm vi S1.** `lung-nccn-2025-screening-nodule-management` có lưu đồ Lung-RADS ("nốt 6–8 mm → chụp lại sau 6 tháng"),
   bộ eval NCCN và các KB triệu chứng QĐ 1514 là nội dung **diễn giải kết quả / chẩn đoán**. Đưa vào RAG của Navigator, LLM có thể trích
   chúng để trả lời "nốt phổi 7 mm của tôi có sao không?" — đúng loại câu hệ thống cam kết không trả lời.
2. **Giấy phép NCCN.** Nhãn "NCCN 2025" thực ra lấy từ dataset `MedGUIDE-MCQA-8K`; `source.yaml` ghi giấy phép chung chung
   "Research and Educational Guideline Dataset". Nội dung NCCN Guidelines® có bản quyền và điều khoản sử dụng hạn chế → cần xác minh giấy
   phép (của cả dataset lẫn NCCN) trước khi dùng; nếu không rõ thì gỡ khỏi repo.
3. **Nội dung sinh/trích bằng LLM chưa được kiểm chứng** (`claude_opus_…`, `gemini_…`) không được làm nguồn trích dẫn y khoa.

**Cần sửa:**
4. **Bản `-vn` chưa dịch xong.** 29/38 file `-vn` vẫn trộn nhiều tiếng Anh; các bản NCI PDQ gần như nguyên văn tiếng Anh (vd. bản vú
   chuyên môn: ~27.000 từ, chỉ vài trăm ký tự có dấu). Bản dịch tự động cũng phải được người có chuyên môn rà.
5. **Thiếu metadata.** Cả 76 file thiếu `min_age`, `max_age`, `publication_date`, `review_status`, `jurisdiction` → bộ lọc tuổi của
   retriever không hoạt động, không phân biệt được bản nháp/đã duyệt.
6. **Nhãn sai nghĩa.** 46/76 file gắn `risk_level: high`, kể cả tài liệu PDQ cho dân số chung; tài liệu triệu chứng QĐ 1514 gắn `average`.
7. **Trùng lặp.** Cặp `-en`/`-vn` cùng nội dung sẽ chiếm chỗ của nhau trong top-k; bản `gemini_…` trùng bản gốc.
8. **File lớn trong git.** PDF 13 MB + Markdown 30.000 dòng; tổng `vinh-data/` ~59 MB → nên lưu đường dẫn nguồn + checksum thay vì file.

## 4. Đề xuất tích hợp (theo thứ tự)

1. **Dùng được ngay sau khi chuẩn hoá:** USPSTF (8) và NCI PDQ bản *patient* + mục khuyến nghị tầm soát của bản *health professional*
   (public domain). Chọn bản `-vn` đã dịch xong, bổ sung đủ frontmatter, đặt `review_status: draft`, chép vào `ai_core/data/guidelines/`.
2. **Dùng cho luật, không cho RAG:** triệu chứng trong QĐ 1514 là nguồn tốt để **mở rộng `red_flags.json`** (thêm pattern tiếng Việt chính
   thống cho red-flag) — vẫn đi qua luật, kèm ca dương/âm tính trong golden set.
3. **Không đưa vào RAG:** lưu đồ NCCN, bộ eval 490 câu NCCN, KB chẩn đoán. Nếu muốn giữ để tham khảo thì tách khỏi đường ingest và ghi rõ.
4. **Còn thiếu:** hướng dẫn **tầm soát** của Bộ Y tế (vd. QĐ 3898/QĐ-BYT 2025 về sàng lọc ung thư vú — xem README guideline), bác sĩ
   rà soát các bản tóm tắt, golden set ≥ 100 ca có bác sĩ gán nhãn, đo `eval --real` trên agent thật.

Mọi tài liệu mới vào `ai_core/data/guidelines/` phải giữ được: `pytest -q` pass, `python -m ai_core.cli eval` không giảm chỉ số
(red-flag recall 100%, citation validity 100%, diagnosis-language 0%).
