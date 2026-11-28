# Guide: Module 2 — Backend & Database

**Bạn sở hữu:** `backend/`. **Bạn cung cấp:** REST API theo [`API_CONTRACT.md`](../protocols/API_CONTRACT.md).
**Bạn tiêu thụ:** `ai_core` theo [`AI_CORE_CONTRACT.md`](../protocols/AI_CORE_CONTRACT.md). Schema DB: [`DB_SCHEMA.md`](../protocols/DB_SCHEMA.md).
**Không cần chờ AI Core:** `USE_MOCK_AGENT=true`.

## 0. Chạy lần đầu

```bash
# từ gốc repo, venv ở .venv/ đã kích hoạt (xem README.md)
python -m pip install -r requirements.txt     # backend + ai_core (editable) + local-embed + openai
[ -f .env ] || cp .env.example .env            # backend đọc .env ở GỐC repo, chạy từ thư mục nào cũng vậy
cd backend
```

**SQLite (nhanh nhất cho dev/test):** `DATABASE_URL=sqlite:///./dev.db` → file `backend/dev.db`, schema tự tạo lúc startup.

```bash
python scripts/seed.py
uvicorn app.main:app --reload --port 8000     # Swagger: http://localhost:8000/docs
pytest -q
```

**PostgreSQL:** bắt buộc `SECRET_KEY` ngẫu nhiên ≥ 32 ký tự (nếu không backend từ chối khởi động), và **chạy Alembic trước seed**:

```bash
(cd .. && docker compose up -d db)
alembic upgrade head          # tạo bảng + alembic_version
python scripts/seed.py        # seed gọi create_all — trên DB đã migrate thì không đổi gì
uvicorn app.main:app --reload --port 8000
```

> Đừng chạy `seed.py` trên Postgres trống khi chưa `alembic upgrade head`: seed sẽ `create_all` mà không ghi `alembic_version`,
> lần migrate sau sẽ lỗi "relation already exists". Lỡ rồi: `docker compose down -v` rồi làm lại theo thứ tự trên.

## 1. Cấu trúc

```
app/api/v1/*        router mỏng: navigator (+ catalog /services, /education), auth, patients, appointments,
                    encounters, doctor, reminders, health
app/api/deps.py     DB, CurrentUser, OptionalUser, Patient, Doctor (require_role), ConsultToken (X-Consult-Token)
app/services/*      toàn bộ nghiệp vụ (bảng dưới)
app/models/*        ORM: users, patient_profiles, consultations, appointments, encounters, reminders,
                    record_events, agent_runs, audit_logs
app/schemas/*       response/request Pydantic; kiểu AI import thẳng từ ai_core.schemas, không định nghĩa lại
app/core/           security.py (bcrypt, JWT), rate_limit.py (sliding window trong bộ nhớ)
alembic/versions/   e4ae8d137edf_init → 7b3c9d2e1f40_navigator_copilot_journey (một chiều, xoá schema cũ)
```

| Service | Trách nhiệm chính |
|---|---|
| `navigator_service` | Tạo phiên ẩn danh (token chỉ lưu SHA-256), xác thực `X-Consult-Token`/Bearer, gửi lượt (≤ 40), gắn phiên khi đăng ký/claim, rate limit tạo phiên |
| `appointment_service` | Đặt lịch (≤ 3 lịch mở, ngày ≥ hôm nay), `priority=urgent` khi phiên có red-flag, nâng ưu tiên khi red-flag xuất hiện sau, hàng chờ bác sĩ, xác nhận, huỷ |
| `encounter_service` | Bắt đầu khám (tạo encounter + brief, idempotent), sinh lại brief, hỏi Copilot, **finalize (HITL)**, quy tắc lộ dữ liệu `to_out`, hỏi đáp của bệnh nhân |
| `record_service` | Hồ sơ xuyên suốt (`record_events`), dựng `PatientRecord` cho Copilot, góc nhìn bệnh nhân vs bác sĩ |
| `agent_service` | Cầu nối `ai_core.api` (gọi trong threadpool, `AgentError` → 502), ghi `agent_runs` |
| `scheduler` | APScheduler: `tick()` mỗi `REMINDER_TICK_SECONDS` chuyển reminder `scheduled → due`; `complete()` sinh chu kỳ kế tiếp |
| `metrics_service` | `/doctor/metrics` (tỉ lệ red-flag, chuyển đổi, fallback rate, latency p50/p95…), `/doctor/agent-runs` |
| `auth_service` | Đăng ký (chỉ role `patient`), đăng nhập, phát JWT |

## 2. Quy tắc nghiệp vụ phải giữ (đều có test)

- **Lộ dữ liệu:** bệnh nhân không bao giờ thấy `brief`, `draft_plan`, `clinical_notes`, trace; `final_plan`/`conclusion`/reminders chỉ
  hiện khi encounter `finalized`; dữ liệu của người khác → 404.
- **Máy trạng thái:** appointment `requested → confirmed → completed | cancelled`; finalize chỉ khi lịch `confirmed` và đúng bác sĩ
  đã bắt đầu khám (403 nếu khác); encounter đã `finalized` → 409.
- **HITL:** kế hoạch bác sĩ gửi lên phải qua `ai_core.guardrails.validate_plan` (nguồn có thật, không ngôn ngữ chẩn đoán) → 400;
  khác bản nháp → audit `plan.edit` before/after; reminder chỉ sinh cho item có `next_due`.
- **Red-flag fail-safe:** cờ red-flag của phiên không bị gỡ; lịch mở của phiên đó được nâng `urgent` (`appointment.escalated`).

## 3. Test (`backend/tests/`)

Mặc định dùng SQLite file tạm (`backend/test.db`) + `TestClient`, fixture trong `conftest.py`, luôn chạy với MockAgent.

**Chạy trên PostgreSQL** (DB đích). Mỗi test drop toàn bộ bảng, nên luôn dùng DB riêng có đuôi `_test`; `conftest.py` từ chối URL khác:

```powershell
docker compose up -d db
docker exec oncoscreen-db createdb -U postgres oncoscreen_test     # một lần
cd backend
# 1) Migration trên DB trống (chạy TRƯỚC pytest: pytest dựng bảng bằng create_all, không qua Alembic)
$env:DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/oncoscreen_test"; $env:SECRET_KEY = "t" * 48
alembic upgrade head; alembic check                                 # "No new upgrade operations detected"
Remove-Item Env:DATABASE_URL, Env:SECRET_KEY
# 2) Test
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/oncoscreen_test"
python -m pytest -q
Remove-Item Env:TEST_DATABASE_URL
```

Bash: thay `$env:X = ...` bằng `export X=...`. Kiểm tra lại migration từ đầu: `docker exec oncoscreen-db dropdb -U postgres oncoscreen_test && docker exec oncoscreen-db createdb -U postgres oncoscreen_test`.

| File | Nội dung |
|---|---|
| `test_auth.py` | register/login/me, sai mật khẩu, không cho tự đăng ký role `doctor` |
| `test_navigator.py` | phiên ẩn danh cần token, gợi ý có nguồn, red-flag → `urgent_care` và không bị gỡ, bảng hỏi, đăng ký/claim gắn phiên + điền sẵn hồ sơ, không lộ lỗi AI |
| `test_journey.py` | hành trình đầy đủ, phân quyền, HITL, máy trạng thái, audit, nâng ưu tiên |
| `test_profile.py`, `test_config.py` | hồ sơ, kiểm `SECRET_KEY` |
| `test_rate_limit.py` | 429 + `Retry-After` khi tạo phiên quá nhanh |
| `test_scheduler_metrics.py` | `scheduler.tick()`, `metrics_service` |

## 4. Biến môi trường riêng của backend

`DATABASE_URL`, `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES` (480), `CORS_ORIGINS`, `USE_MOCK_AGENT`, `REMINDER_TICK_SECONDS` (60),
`CONSULT_CREATE_LIMIT` (10) / `CONSULT_CREATE_WINDOW_SECONDS` (600; `0` = tắt). Đổi env → cập nhật `.env.example`.

## 5. Giới hạn đã biết

- `POST /auth/login` **chưa có rate limit** (dò mật khẩu được); rate limiter hiện là bộ nhớ một tiến trình — nhiều worker cần Redis/proxy.
- JWT không có refresh/thu hồi; mọi bác sĩ xem được mọi bệnh nhân (chưa phân công); tài khoản bác sĩ chỉ tạo qua seed.

## 6. Đừng làm

- Đừng import `ai_core.agents/*`, `ai_core.rag/*` — chỉ `ai_core.api`, `ai_core.schemas`, `ai_core.guardrails`.
- Đừng nhét logic vào router. Router → service.
- Đừng trả `brief`/`draft_plan` cho bệnh nhân dù chỉ để "tiện debug". Đừng sửa migration đã merge — tạo migration mới.
