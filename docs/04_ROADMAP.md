# 04 — Lộ trình 5 tuần & mốc bàn giao

> **Cập nhật 27/10/2026 — đổi scope:** luồng `screening_sessions` (bảng hỏi → AI soạn kế hoạch → duyệt) đã được thay bằng hành trình Navigator → đặt lịch → Clinical Copilot → theo dõi. Nguồn sự thật hiện hành: `docs/00_OVERVIEW.md`, `docs/02_BUSINESS_FLOW.md`, `docs/05_AGENT_RELIABILITY.md` và các file trong `docs/protocols/`. Checklist bên dưới là lịch sử triển khai giai đoạn trước.

## Baseline sau khi chốt contract

`ai_core/ai_core/schemas.py`, `MockAgent`, API contract và type mirror của Frontend đã
được đồng bộ. FE và BE có thể phát triển song song bằng MockAgent; contract không đổi
trong các tuần sau nếu không có PR `contract/*` được cả nhóm duyệt.

| Hạng mục | Trạng thái |
|---|---|
| Schema/invariant cho `red_flag` và `pending_review` | Đã hoàn thiện |
| MockAgent với questionnaire, red-flag, screening plan và source | Đã hoàn thiện |
| FE type mirror và quy tắc API merge answers/HITL | Đã cập nhật |
| AI thật: LangGraph, RAG, assess risk, recommend | Chưa hoàn thiện |
| Backend/Frontend tích hợp đầy đủ | Chưa hoàn thiện |

## Phân công theo tuần

| Tuần | AI Core & Data — Tuyến | Backend & Database | Frontend UI/UX | Mốc chung |
|---|---|---|---|---|
| **1. Chạy được nền tảng** | Chạy test schema/mock; bổ sung test 5 red-flag và 5 ca bình thường; chốt dữ liệu questionnaire | Cài dependency, chạy SQLite/PostgreSQL; xác nhận auth, profile, session với MockAgent | Chạy mock API; hoàn thiện login, redirect role, typecheck | FE/BE đi qua được `POST /sessions` và `POST /answers` với mock |
| **2. MVP MockAgent** | Kiểm tra đủ 3 ca chuẩn; chuẩn hóa source fixture và trace ID; hỗ trợ BE debug | Hoàn thiện visibility, merge answers, status transition và HITL approve/reject | Hoàn thiện survey động, patient result, doctor queue và review form | Chạy đủ happy path và red-flag bằng MockAgent |
| **3. AI thật** | Implement assess risk, RAG ingest/retriever, recommender, LangGraph và guideline tối thiểu breast/lung/colorectal/cervical | Đổi `USE_MOCK_AGENT=false`, xử lý lỗi AI/502, lưu risk/draft/trace đúng schema | Hiển thị nguồn, risk assessment, polling pending và lỗi AI | Chạy được patient → AI thật → doctor review |
| **4. Reminder & hardening** | Implement education, guardrail retry, eval 10 ca và kiểm tra grounded sources | Hoàn thiện scheduler, reminder due/complete, audit log, seed và test phân quyền | Hoàn thiện reminders, education, disclaimer, red-flag UI, responsive | Ba kịch bản trong `02_BUSINESS_FLOW.md` chạy end-to-end |
| **5. Đóng gói** | Chốt eval, prompt, tài liệu kiến trúc và phần AI trong báo cáo | Full test, migration từ DB trống, hướng dẫn chạy và phần BE/DB trong báo cáo | Build/lint/typecheck, UX polish, quay demo và phần FE trong báo cáo | Demo 3 phút, checklist DoD và bộ hồ sơ nộp hoàn chỉnh |

## Quy tắc bàn giao

- Cuối mỗi tuần, mỗi thành viên phải demo phần mình trên dữ liệu thật hoặc fixture đã ghi rõ.
- FE không chờ BE: dùng `NEXT_PUBLIC_USE_MOCK_API=true` và dữ liệu trong `src/mocks`.
- BE không chờ AI thật: dùng `USE_MOCK_AGENT=true` và chỉ import `ai_core.api`, `ai_core.schemas`.
- Mọi thay đổi schema/API/type mirror phải đi cùng một PR `contract/*` và có cả 3 thành viên review.
- Chỉ coi là hoàn thành khi test liên quan, lint/typecheck và hướng dẫn chạy thủ công đều cập nhật.

## Kịch bản bắt buộc khi nghiệm thu (theo scope hiện hành)

Nguồn: `02_BUSINESS_FLOW.md` § "Kịch bản demo"; đã tự động hoá bằng `cd frontend && npm run e2e`.

1. Nữ 45 tuổi, mẹ ung thư vú → Navigator gợi ý có nguồn → tạo tài khoản → đặt lịch → bác sĩ mở brief Copilot, điền ngày hẹn, duyệt → bệnh nhân thấy kết luận, kế hoạch và nhắc lịch.
2. Nam 55 tuổi, 30 gói-năm (bảng hỏi nhanh) → gợi ý LDCT phổi → Copilot hỏi thêm thời gian bỏ thuốc.
3. Triệu chứng red-flag → ngắt tư vấn, cảnh báo, lịch ưu tiên lên đầu hàng chờ; brief không có kế hoạch tầm soát, không tạo reminder.
4. Hỏi diễn giải kết quả PSA → từ chối chẩn đoán, mời đặt lịch.
