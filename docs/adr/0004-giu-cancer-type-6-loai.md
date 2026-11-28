# ADR-0004: Giữ `CancerType` 6 loại + `other`, chưa mở rộng lên 10 loại

**Trạng thái:** Proposed (chờ cả 3 thành viên duyệt, vì liên quan contract) · **Ngày:** 2026-11-05

## Bối cảnh
Báo cáo tiến độ (04/11) có ghi một kế hoạch mở rộng sang 10 loại ung thư (thêm buồng trứng, dạ dày, vòm họng, tuyến giáp),
dẫn từ `docs/CANCER_SCREENING_DATA_SOURCES.md`. Mở rộng `CancerType` là đổi contract ở 4 nơi (`schemas.py`, `types/api.ts`,
`AI_CORE_CONTRACT.md`, `API_CONTRACT.md`) và khoảng 75 chỗ dùng trong `ai_core/` + `backend/`. Nguyên tắc S2 còn đòi hỏi
mỗi loại mới phải có luật tầm soát kèm nguồn.

Kết quả rà soát `vinh-data/` ngày 05/11/2026:

| Nguồn trong `vinh-data/` | Loại ung thư | Dùng được cho tầm soát? |
|---|---|---|
| `guidelines/_manifest.jsonl` (76 tài liệu song ngữ) | đúng 6 loại + `other`: colorectal 16, lung 15, liver 11, breast 10, prostate 10, cervical 7, other 7 | Có, nhưng đều nằm trong 6 loại hiện có |
| `raw_data/` (60 file) | 6 loại + `other` | Như trên |
| `guidelines/other-*` | ung thư miệng, ung thư da (USPSTF **Grade I**: chưa đủ bằng chứng), đánh giá nguy cơ BRCA, triệu chứng QĐ 1514 | Không có khuyến nghị tầm soát cho người không triệu chứng |
| `clinical_diagnosis_knowledge_base*`, `claude_opus_knowledge_base.json` (61–69 bệnh) | ~60 bệnh ung bướu, **có** buồng trứng, vòm họng, tuyến giáp, tụy, thực quản… | **Không**: đây là QĐ 1514/QĐ-BYT *Hướng dẫn chẩn đoán và điều trị* (triệu chứng, chẩn đoán, điều trị), trái S1 nếu đưa vào Navigator. Riêng 2 file Claude/Gemini do LLM sinh, chưa kiểm chứng xuất xứ |
| `evaluation/nccn_screening_eval_suite.jsonl` (490 ca) | nốt phổi 336, theo dõi HCC 84, theo dõi sau đại trực tràng 70 | Không: đây là xử trí sau khi đã có kết quả bất thường (diễn giải kết quả, trái S1) |

Ngoài ra, file `docs/CANCER_SCREENING_DATA_SOURCES.md` mà báo cáo dẫn **không còn tồn tại** trong repo và chưa từng được commit.
Không có tài liệu tầm soát nào cho **dạ dày** (không tìm thấy trong guideline hay raw_data).

## Quyết định
1. **Không mở rộng `CancerType` ở giai đoạn này.** Giữ `breast, cervical, colorectal, liver, lung, prostate, other`.
   Contract, luật và UI không đổi.
2. Tích hợp `vinh-data/` (task #5) chỉ nạp tài liệu **tầm soát** thuộc 6 loại hiện có, ánh xạ `doc_id` theo quy ước
   `<cancer_type>_<source>_<year>`. Loại khỏi Navigator: KB chẩn đoán QĐ 1514, bộ eval NCCN xử trí nốt/HCC, và các file KB do LLM sinh.
3. Tài liệu `other-*` (miệng, da: Grade I; BRCA) giữ ở dạng tham khảo `other`. Không sinh luật/khuyến nghị tầm soát từ đó.

**Đã thực hiện (05/11/2026, task #5):** nhập 11 tài liệu theo đúng phạm vi trên, kèm metadata `audience`, bộ lọc nguy cơ và eval retrieval. Chi tiết: `docs/05_AGENT_RELIABILITY.md` §3.1, §3.3, §7.

**Chốt nguồn (29/11/2026):** commit `ad5f4c8` ("Sua data") viết lại `vinh-data/` (bỏ 6 bản NCI PDQ chuyên gia và
USPSTF 2019 BRCA, rút gọn NCCN, đổi tên file). Quyết định: **giữ nguyên 11 tài liệu đã nhập**; importer đọc nguồn qua
`git show` tại commit `861a7cd` (trước `ad5f4c8`), `origin` ghi `…@861a7cd`. Nội dung RAG và mọi số liệu eval không đổi.
Tài liệu từ `vinh-data/` mới chỉ vào kho qua `Import` riêng có duyệt (sửa nhãn `audience`, ghi `authored_by: ai_summary`,
bỏ mục diễn giải kết quả, không trùng `doc_id`).

## Điều kiện để xem xét lại
Chỉ mở PR `contract/*` thêm một loại mới khi có **đồng thời**:
- (a) Một nguồn tầm soát chính thức cho người không triệu chứng (ưu tiên Bộ Y tế Việt Nam), đủ để viết luật
  `screening_rules.json` gồm đối tượng, tuổi, phương pháp và chu kỳ (S2).
- (b) Bác sĩ trong nhóm duyệt nội dung (`review_status`).
- (c) Cả 3 thành viên duyệt PR `contract/*`.

Hướng đáng cân nhắc trước tiên: thêm `ovarian` **chỉ cho tiền sử gia đình** (`family_history`) để kích hoạt gợi ý *đánh giá
nguy cơ BRCA / tư vấn di truyền* (USPSTF 2019 BRCA đã có trong `vinh-data/guidelines/other-uspstf-2019-brca-*`). Đây là
khuyến nghị đánh giá nguy cơ, không phải tầm soát ung thư buồng trứng.

## Hệ quả
+ Không đổi contract nên không có rủi ro vỡ đồng bộ FE/BE/AI. Mọi gợi ý vẫn có nguồn và do luật sinh (S2).
+ Không đưa nội dung chẩn đoán/điều trị vào luồng người dân (S1).
− Người dùng hỏi về 4 loại kia (hoặc ung thư khác) chỉ nhận câu trả lời chung từ nguồn `other` hoặc lời khuyên trao đổi với bác sĩ.
  Tiền sử gia đình buồng trứng/dạ dày… vẫn ghi nhận được dưới dạng `other`.
