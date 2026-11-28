# Protocol: Definition of Done (DoD)

Một task/PR được coi là **xong** khi đủ:

## Mọi PR
- [ ] Chạy được local theo hướng dẫn trong guide của khối.
- [ ] Không phá contract (`schemas.py`, `API_CONTRACT.md`, `types/api.ts`) — hoặc là PR `contract/*` có cả 3 approve.
- [ ] Lint pass (`ruff` / `npm run lint`).
- [ ] Test liên quan pass; thêm test cho logic mới (tối thiểu happy path + 1 edge case).
- [ ] Không commit secret, file sinh ra (`vector_store/`, `.db`, `node_modules`).
- [ ] Điền PR template; mô tả **cách test thủ công**.
- [ ] Nếu đổi env → cập nhật `.env.example` + guide.

## Riêng AI Core
- [ ] Output validate được bằng schema (`NavigatorReply`, `ClinicalBrief`, `QuestionAnswer`… `model_validate` không lỗi).
- [ ] Mỗi `ScreeningSuggestion` / `PlanItem` có ≥1 source trỏ tới tài liệu có thật trong `ai_core/data/guidelines/` (không phải placeholder).
- [ ] Đổi red-flag/intake: thêm ca dương tính **và** ca phủ định/âm tính vào golden set; `python -m ai_core.cli eval` giữ red-flag recall 100%, citation validity 100%, diagnosis-language 0%.
- [ ] Prompt không chứa từ ngữ chẩn đoán ("bạn bị", "bạn mắc"…); guardrail test pass.

## Riêng Backend
- [ ] Endpoint có trong Swagger `/docs`, request/response khớp `API_CONTRACT.md`.
- [ ] Test quyền: bệnh nhân không thấy `brief`/`draft_plan`/`clinical_notes`; bệnh nhân A không đọc dữ liệu của B (404); chỉ bác sĩ đã bắt đầu khám mới finalize được.
- [ ] Migration (nếu đổi schema) chạy được từ DB trống (`alembic upgrade head` trên Postgres) và `alembic check` không báo lệch.

## Riêng Frontend
- [ ] Chạy được với `NEXT_PUBLIC_USE_MOCK_API=true` **và** `false`.
- [ ] Màn kết quả luôn hiển thị `Disclaimer`; màn red-flag hiển thị `RedFlagAlert`.
- [ ] Responsive tối thiểu ở 390px (điện thoại) và 1280px.
- [ ] Không có lỗi TypeScript (`npm run build` pass).

## Mốc tích hợp (M2)
- [ ] 4 kịch bản demo trong `02_BUSINESS_FLOW.md` pass `npm run e2e` (MockAgent) **và** chạy tay được với `USE_MOCK_AGENT=false` (trace `generator=llm`).
