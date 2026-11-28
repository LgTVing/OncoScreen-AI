


































# 06 — Triển khai OncoScreen AI lên AWS (môn Điện toán đám mây)

> **Trạng thái:** thiết kế đề xuất, chưa tạo tài nguyên. Số liệu Free Tier/giá tra cứu tháng 10/2026, region `us-east-1`;
> chính sách AWS thay đổi theo thời điểm → kiểm tra lại trên console trước khi tạo. Mục † là số liệu chưa xác minh từ trang chính thức.
>
> **Phạm vi:** `00_OVERVIEW.md` xếp "deploy cloud" ngoài phạm vi MVP. Tài liệu này phục vụ môn Cloud: **không đổi contract**
> (`API_CONTRACT.md`, `AI_CORE_CONTRACT.md`, `schemas.py`, `types/api.ts`), không đổi luồng nghiệp vụ. Mọi thay đổi code
> nằm sau cờ cấu hình; chạy local giữ nguyên như hiện tại.

## 0. Tóm tắt

- **Một tài khoản AWS mới, chọn Free plan**: 6 tháng, $100 credits khi đăng ký + tối đa $100 từ 5 hoạt động. Free plan
  không bao giờ tính tiền — hết credits/hết hạn thì **tài khoản bị đóng**, nên rủi ro là mất môi trường giữa kỳ, không phải hoá đơn.
- **Kiến trúc lai**: lõi 2 tầng **EC2 + RDS** (gần như không sửa code) + **vành đai serverless hướng sự kiện**
  (EventBridge, SQS, Lambda, SES, SNS, Step Functions, DynamoDB) + **Amazon Bedrock** thay OpenRouter.
- **~30 dịch vụ AWS ở mức lõi + nên có, ~45 nếu làm cả phần mở rộng** — mỗi dịch vụ có vai trò thật trong hệ thống (mục 5).
- **Chi phí ước ~$22–26/tháng** khi tắt EC2/RDS ngoài giờ → **~$140–170 cho 6 tháng** (gồm tháng demo), nằm trong $200
  credits nếu làm đủ 5 hoạt động.
- Khác kế hoạch Smart Parking trước: **không phụ thuộc phần cứng**. Mỗi thành viên chỉ cần laptop + IAM user riêng.

## 1. Kế thừa từ kế hoạch Smart Parking

| Giữ lại | Bỏ đi |
|---|---|
| Tạo AWS Budget **trước** mọi tài nguyên; quy ước tên `oncoscreen-dev-*` | AWS IoT Core, certificate/policy theo thiết bị, IoT Rules |
| IAM tối thiểu theo từng thành phần; không nhúng access key vào máy chủ | Phụ thuộc Raspberry Pi/ESP — nguyên nhân khó triển khai khi nhiều thành viên |
| Không log dữ liệu định danh; log retention ngắn | DynamoDB làm DB chính (OncoScreen đã có PostgreSQL + Alembic) |
| SES sandbox: chỉ gửi tới email đã xác minh của nhóm | |
| Cấu hình/secret để ngoài repo; `.env.example` chỉ chứa tên biến | |
| Dọn tài nguyên sau đồ án | |

## 2. Free Tier hiện hành (tài khoản tạo từ 15/07/2025)

### 2.1 Free plan và Paid plan

| | Free plan (khuyến nghị) | Paid plan |
|---|---|---|
| Credits | $100 khi đăng ký + tối đa $100 từ hoạt động | Như Free plan |
| Thời hạn | 6 tháng **hoặc** khi hết credits, tuỳ điều nào đến trước | Không giới hạn |
| Khi hết | Tài khoản đóng; AWS giữ dữ liệu 90 ngày; nâng Paid plan trong 90 ngày để khôi phục, credits còn lại được chuyển sang | Tính phí phần vượt credits |
| Dịch vụ | Một nhóm dịch vụ chọn lọc (~90+); chặn Savings Plans, Reserved Instances, phần lớn AWS Marketplace | Toàn bộ |

Credits phải dùng trong 12 tháng kể từ ngày tạo tài khoản. **Đồng hồ 6 tháng chạy từ lúc đăng ký** → chỉ tạo tài khoản
khi nhóm sẵn sàng làm (mục 10), không tạo sớm "để giữ chỗ".

### 2.2 Năm hoạt động, mỗi hoạt động +$20 — trùng đúng dịch vụ kiến trúc cần

Làm trong widget **Explore AWS** ở Console Home (lọc "Earn AWS credits"), ngay tuần 1:

| Hoạt động | Dùng lại trong dự án |
|---|---|
| Launch an instance using Amazon EC2 | Máy chủ backend |
| Use a foundation model in the Amazon Bedrock playground | Thử model tiếng Việt trước khi chọn |
| Set up a cost budget using AWS Budgets | Budget tổng của dự án |
| Create a web app using AWS Lambda (function URL) | Làm quen trước khi viết Lambda notifier |
| Create an Amazon RDS database | CSDL PostgreSQL |

### 2.3 Những việc làm Free plan **tự nâng lên Paid** (mất quyền dùng/nhận credits)

- Tham gia **AWS Organizations**, dựng **Control Tower** → không dùng IAM Identity Center dạng organization; dùng IAM user (mục 9.3).
- **Đánh dấu tài khoản HIPAA** — dù là dự án y tế, **không bật**. Dự án chỉ dùng dữ liệu giả.
- Tham gia APN, ký Enterprise Agreement, mua Skill Builder Team.

Ngoài ra: **Bedrock AgentCore chỉ có ở Paid plan**; **CloudFront flat-rate plan không dùng được với tài khoản Free Tier**
(vẫn được Always Free của CloudFront theo giá thường).

### 2.4 Always Free (cả hai plan, không trừ credits)

| Dịch vụ | Hạn mức/tháng | Nguồn |
|---|---|---|
| Lambda | 1 triệu request + 400.000 GB-giây | trang Free Tier serverless |
| Step Functions (Standard) | 4.000 state transition | trang Free Tier serverless |
| SQS | 1 triệu request | trang Free Tier serverless |
| SNS | 1 triệu publish, 100.000 HTTP, 1.000 email | trang Free Tier serverless |
| DynamoDB | 25 GB, 25 WCU + 25 RCU (chế độ provisioned) | trang Free Tier serverless |
| CloudFront | 1 TB truyền ra, 10 triệu request, 2 triệu CloudFront Functions | † |
| CloudWatch | 10 custom metric, 10 alarm, 1 triệu API request, ~5 GB log, 3 dashboard | † |
| X-Ray | 100.000 trace ghi, 1 triệu trace đọc | † |
| Cognito | 10.000 MAU (tier Lite/Essentials) | † |
| KMS | 20.000 request (khoá AWS-managed miễn phí) | † |
| CodeBuild / CodePipeline V2 | 100 phút build (general1.small) / 100 phút action | † |
| EventBridge Scheduler | 14 triệu lời gọi | † |

**Miễn phí bản chất** (chỉ trả cho tài nguyên bên dưới): VPC, IAM, CloudFormation/CDK, ACM public certificate,
SSM Parameter Store (standard) + Session Manager + Run Command, CloudTrail event history 90 ngày, Cost Explorer,
Cost Anomaly Detection, CodeDeploy tới EC2, ECS control plane (EC2 launch type), IAM Access Analyzer (external access).

**Trừ vào credits:** EC2, EBS, public IPv4, RDS, S3, ECR, API Gateway, Amplify, Bedrock, SES, Route 53, WAF,
Secrets Manager, KMS customer-managed key, Firehose, Athena, Glue crawler.

## 3. Kiến trúc đề xuất

```
                      Trình duyệt (người dân · bệnh nhân · bác sĩ)
                           │ HTTPS                          │ HTTPS
                           ▼                                ▼
          AWS Amplify Hosting (Next.js 14)        Amazon CloudFront  ◄── ACM · WAF* · Route 53*
           build từ GitHub, preview theo PR        /api/v1/* → EC2, không cache, timeout 60s
                                                            │ HTTP; SG chỉ nhận CloudFront prefix list
 ┌──────────────────────── VPC (2 AZ, KHÔNG NAT Gateway) ───┼──────────────────────────────────┐
 │  Public subnet                                           ▼                                  │
 │    EC2 t3.small · Docker: backend FastAPI + ai_core (1 worker, APScheduler)                 │
 │    IAM role · SSM Session Manager (không mở SSH) · CloudWatch Agent · Elastic IP            │
 │                       │ 5432, SG → SG                                                       │
 │  Private subnet       ▼                                                                     │
 │    RDS PostgreSQL 16 · db.t4g.micro · Single-AZ · mã hoá KMS · backup 7 ngày                │
 └─────────────────────────────────────────────────────────────────────────────────────────────┘
      │ IAM role của EC2 (không API key)
      ├──► Amazon Bedrock: LLM cho Navigator/Copilot + Titan Text Embeddings V2
      ├──► ECR (image) · SSM Parameter Store (secret) · S3 (vector store đã build)
      └──► EventBridge bus "oncoscreen" (sự kiện chỉ chứa ID, không nội dung y tế)
              ├─ reminder.due ───────► SQS (+DLQ) ─► Lambda notifier ─► SES email  (DynamoDB chống gửi trùng)
              └─ appointment.urgent ─► SNS ─► email bác sĩ trực

 Kho tri thức  S3 guidelines/*.md ─► EventBridge ─► Step Functions: Lambda kiểm frontmatter
               ─► CodeBuild chạy ingest ─► S3 vector_store ─► SSM Run Command nạp lại trên EC2 ─► SNS báo kết quả
 Quan sát      CloudWatch Logs (trace JSON) ─► Metric filter ─► Alarm ─► SNS
               └─► Data Firehose ─► S3 data lake ─► Glue Data Catalog ─► Athena     X-Ray · Dashboard · RUM*
 Vận hành      EventBridge Scheduler bật/tắt EC2 + RDS · CloudFormation/CDK · CodePipeline/CodeBuild/CodeDeploy
               IAM · KMS · CloudTrail · GuardDuty* · Budgets · Cost Anomaly Detection           (* = tuỳ chọn)
```

### Vì sao chọn như vậy

| Quyết định | Lý do | Phương án bị loại |
|---|---|---|
| Backend chạy trên **EC2 + Docker** | Không sửa code: APScheduler chạy trong process, LangGraph gọi LLM nhiều bước có thể quá 30 s (giới hạn API Gateway), RAM đủ cho chromadb | Lambda (xem mục 12), ECS Fargate/ECS Express Mode (cần ALB ~$16+/tháng), App Runner (**đóng với khách hàng mới từ 30/04/2026**) |
| **EC2 ở public subnet, RDS ở private subnet, không NAT** | EC2 tự ra Internet gọi Bedrock/SES; RDS chỉ nhận kết nối từ SG của EC2 | NAT Gateway ~$33/tháng; VPC interface endpoint ~$7/tháng/endpoint/AZ |
| **CloudFront trước EC2** | HTTPS miễn phí (ACM), Always Free, chặn truy cập thẳng EC2 bằng managed prefix list | ALB (tốn phí giờ) |
| **Amplify Hosting cho frontend** | Next.js 14 có route động (`/doctor/encounters/[id]`, `/patient/visits/[id]`) → static export phải sửa route; Amplify chạy SSR, tự build theo nhánh/PR | S3 + CloudFront (chỉ khi Frontend chuyển sang `output: 'export'` + query param) |
| **t3.small (x86, 2 GB)** | Image build trên laptop/CI x86 chạy thẳng; 1 GB của t3.micro dễ OOM với chromadb + LangGraph | t4g.small rẻ hơn ~20% nhưng phải build image ARM |
| **Lambda chỉ ở vành đai** | Notifier/ingest không cần truy cập RDS → Lambda ngoài VPC, không cần NAT | Lambda trong VPC |

## 4. Ánh xạ thành phần hiện tại → AWS

| Local hiện tại | Trên AWS | Thay đổi code |
|---|---|---|
| `npm run build` / `next start` | Amplify Hosting, `appRoot: frontend` | Không. Đặt `NEXT_PUBLIC_API_BASE_URL=https://<cloudfront>/api/v1` trong Amplify env |
| `uvicorn app.main:app` | Container trên EC2, image ở ECR | Thêm `backend/Dockerfile`. **Chạy 1 worker** — mỗi worker tự start APScheduler, nhiều worker sẽ tick trùng |
| `docker compose` Postgres | RDS PostgreSQL 16 | Không. `DATABASE_URL` mới; `alembic upgrade head` khi deploy |
| `.env` | SSM Parameter Store (SecureString) | Không đổi logic; entrypoint của container nạp parameter → env (mục 8) |
| `LLM_PROVIDER=openrouter` | Amazon Bedrock | `ai_core/llm.py`: thêm nhánh `bedrock` (`langchain-aws`), xác thực bằng IAM role |
| `EMBEDDING_PROVIDER=local` (sentence-transformers) | Bedrock Titan Text Embeddings V2 | `ai_core/rag/embeddings.py`: thêm nhánh `bedrock` (chromadb có sẵn `AmazonBedrockEmbeddingFunction`); image nhẹ hơn vì bỏ torch |
| `ai_core/data/vector_store` (Chroma) | Build trong CodeBuild → `s3://…/vector_store.tar.gz` → tải về khi container khởi động | Không (script ngoài package) |
| APScheduler tick | Giữ nguyên trong process | Tuỳ chọn: phát sự kiện `reminder.due` (mục 8) |
| Log JSON logger `ai_core.trace` | CloudWatch Logs qua log driver `awslogs` | Không |
| `observability.add_sink` | Tuỳ chọn: sink OpenTelemetry → X-Ray | Thêm sink, không đổi `emit` |
| `backend/scripts/seed.py` | Chạy một lần qua SSM Run Command | Không. **Chỉ dữ liệu giả** |
| `.github/workflows/ci.yml` | Giữ CI; thêm deploy qua CodePipeline hoặc GitHub Actions OIDC | Thêm workflow/pipeline |

## 5. Danh mục dịch vụ theo nhóm

Mức: **★ lõi** (cần để chạy) · **◆ nên có** (điểm cộng rõ, rẻ) · **○ mở rộng** (nếu còn thời gian/credits).

### 5.1 Compute & container

| Dịch vụ | Vai trò trong OncoScreen | Chi phí | Mức |
|---|---|---|---|
| Amazon EC2 | Chạy container backend + ai_core | Credits (~$15/tháng 24/7) | ★ |
| Amazon EBS | Ổ gp3 20 GB cho EC2 | Credits (~$1,6/tháng) | ★ |
| Amazon ECR | Lưu image backend; lifecycle giữ 5 image gần nhất | Credits (cents) | ★ |
| AWS Lambda | Notifier gửi nhắc lịch, kiểm tra frontmatter guideline | Always Free | ◆ |
| Amazon ECS (EC2 launch type) | Thay `docker run` bằng service ECS trên chính EC2 đó, rolling deploy | Control plane miễn phí | ○ |

### 5.2 Database & storage

| Dịch vụ | Vai trò | Chi phí | Mức |
|---|---|---|---|
| Amazon RDS for PostgreSQL | CSDL nghiệp vụ (consultations, encounters, record_events, agent_runs…) | Credits (~$14/tháng 24/7) | ★ |
| Amazon S3 | Bucket `knowledge` (guideline), `artifacts` (vector store), `datalake` (trace), `exports` (pg_dump) | Credits (cents) | ★ |
| Amazon DynamoDB | Bảng `notifications` chống gửi trùng (SQS giao ít nhất một lần) — conditional write theo `reminder_id` | Always Free | ◆ |
| pgvector trên RDS | Thay Chroma bằng vector trong PostgreSQL — bỏ bước đồng bộ vector store | Không thêm | ○ |

### 5.3 AI/ML

| Dịch vụ | Vai trò | Chi phí | Mức |
|---|---|---|---|
| Amazon Bedrock (LLM) | Model cho Navigator/Copilot. Dev: Amazon Nova Micro/Lite (first-party, rẻ). Demo: model mạnh hơn, chọn bằng **golden set** (`python -m ai_core.cli eval`) | Credits; Nova Lite ~$0,06/$0,24 mỗi 1M token vào/ra | ★ |
| Bedrock embeddings | Titan Text Embeddings V2 (đa ngôn ngữ) cho RAG lai | ~$0,02/1M token — corpus nhỏ | ★ |
| Bedrock Guardrails | **Lớp bổ sung** sau `guardrails/safety.py` (denied topic: chẩn đoán, diễn giải xét nghiệm). Không thay guardrail rule-based; phải test tiếng Việt | Credits | ○ |
| Bedrock Knowledge Bases | Dựng KB đối chứng với RAG tự viết, so sánh trên golden set → số liệu cho báo cáo | Credits | ○ |
| Amazon Translate | Dịch nháp guideline tiếng Anh (USPSTF) sang tiếng Việt; **bác sĩ duyệt trước khi ingest** | Credits | ○ |

**Không dùng:** Amazon Textract/Comprehend Medical để đọc kết quả xét nghiệm (vi phạm S1; Comprehend Medical không hỗ trợ
tiếng Việt), SageMaker endpoint (tính giờ), Kendra, OpenSearch Serverless (tối thiểu vài trăm USD/tháng).

Lưu ý Bedrock trên Free plan: model của bên thứ ba (vd. Anthropic) bán qua Marketplace, có thể cần form use case; đã có
báo cáo tài khoản Free Tier bị chặn hoặc quota 0. Nếu gặp → dùng Amazon Nova. Bedrock không dùng prompt để huấn luyện
model, nhưng **vẫn chỉ đưa dữ liệu giả**.

### 5.4 Networking & phân phối nội dung

| Dịch vụ | Vai trò | Chi phí | Mức |
|---|---|---|---|
| Amazon VPC | 2 AZ, public + private subnet, IGW, route table, security group, DB subnet group | Miễn phí (trừ IPv4) | ★ |
| Amazon CloudFront | Phân phối API, HTTPS; behavior `/api/v1/*`: `CachingDisabled`, forward `Authorization` + `X-Consult-Token`, origin timeout 60 s (Copilot brief) | Always Free | ★ |
| AWS Amplify Hosting | Build + host Next.js SSR từ GitHub, preview theo PR cho 3 thành viên | Credits (< $1/tháng) | ★ |
| AWS Certificate Manager | Certificate cho CloudFront/domain riêng | Miễn phí | ★ |
| Amazon Route 53 | Domain riêng (`app.`, `api.`) | $0,50/hosted zone + domain (có thể không trừ credits) | ○ |
| AWS WAF | Managed rule (Core, Known bad inputs) + rate limit cho `/api/v1/navigator/*` (endpoint công khai) | ~$6–8/tháng → **chỉ bật tháng demo** | ○ |

### 5.5 Tích hợp hướng sự kiện

| Dịch vụ | Vai trò | Chi phí | Mức |
|---|---|---|---|
| Amazon EventBridge (bus) | Bus `oncoscreen`: `reminder.due`, `appointment.urgent`, `encounter.finalized`; rule fan-out | ~$1/1M sự kiện tuỳ biến | ◆ |
| EventBridge Scheduler | Cron bật/tắt EC2 + RDS (universal target `ec2:stopInstances`, `rds:stopDBInstance`), không cần Lambda | Free tier † | ◆ |
| Amazon SQS | Hàng đợi nhắc lịch + DLQ, SSE bật | Always Free | ◆ |
| Amazon SNS | `appointment.urgent` (ca red-flag) → email bác sĩ trực; alarm → email nhóm | Always Free | ◆ |
| Amazon SES | Email nhắc tái tầm soát (sandbox: chỉ tới email đã xác minh) | Credits ($0,10/1.000 email) | ◆ |
| AWS Step Functions | Pipeline nạp kho tri thức (mục 3) | Always Free | ○ |

### 5.6 Bảo mật & định danh

| Dịch vụ | Vai trò | Chi phí | Mức |
|---|---|---|---|
| AWS IAM | Role cho EC2/Lambda/CodeBuild; user + group cho thành viên; permission boundary chặn tài nguyên đắt (mục 9.3) | Miễn phí | ★ |
| AWS KMS | Mã hoá RDS, EBS, S3, SQS, Parameter Store | Khoá AWS-managed miễn phí; CMK $1/tháng | ★ |
| SSM Parameter Store | `DATABASE_URL`, `SECRET_KEY`, tên model (SecureString) | Miễn phí | ★ |
| AWS CloudTrail | Nhật ký thao tác trên tài khoản (ai tạo/xoá gì) | Event history miễn phí | ★ |
| IAM Access Analyzer | Phát hiện S3/role bị chia sẻ ra ngoài | Miễn phí (external access) | ◆ |
| AWS Secrets Manager | Xoay vòng mật khẩu RDS tự động | $0,40/secret/tháng | ○ |
| Amazon GuardDuty / Security Hub | Phát hiện mối đe doạ, chấm điểm cấu hình — bật trong 30 ngày dùng thử, trùng tháng demo | Dùng thử | ○ |
| AWS Config | Rule: S3 không public, RDS mã hoá, SG không mở 0.0.0.0/0:22 | ~$0,003/config item | ○ |
| Amazon Cognito | **Không khuyến nghị**: backend đã có bcrypt + JWT; chuyển sang Cognito là đổi contract ở 3 nơi | Always Free | — |

### 5.7 Quan sát (observability)

| Dịch vụ | Vai trò | Chi phí | Mức |
|---|---|---|---|
| CloudWatch Logs + Logs Insights | Log container; truy vấn trace theo `trace_id`, node lỗi, độ trễ. Retention 14 ngày | Always Free (~5 GB) | ★ |
| CloudWatch Metrics/Alarms | Metric filter từ log trace: số lần fallback, red-flag, guardrail chặn, p95 `duration_ms`; alarm CPU EC2, storage RDS, DLQ > 0 | Always Free (10 alarm) | ★ |
| CloudWatch Dashboards | 1 dashboard "Sức khoẻ agent" cho demo | Always Free (3) | ◆ |
| AWS X-Ray (qua ADOT/OpenTelemetry) | Trace end-to-end request → node LangGraph → Bedrock; đúng mục "Exporter OpenTelemetry" trong phần nâng cao | Always Free † | ○ |
| CloudWatch RUM | Hiệu năng/lỗi phía trình duyệt — phần quan sát của thành viên Frontend | ~$1/100.000 event | ○ |
| CloudWatch Synthetics | Canary chạy hành trình Navigator mỗi 30 phút | Credits | ○ |
| Data Firehose + Glue Data Catalog + Athena | Log trace → S3 (data lake) → truy vấn SQL thống kê agent theo ngày | Credits (cents) | ○ |

### 5.8 DevOps & hạ tầng dạng code

| Dịch vụ | Vai trò | Chi phí | Mức |
|---|---|---|---|
| AWS CloudFormation / CDK (Python) | Toàn bộ hạ tầng là code trong `infra/` → dựng/xoá bằng một lệnh | Miễn phí | ★ |
| AWS CodeBuild | Build image backend, chạy ingest | Always Free (100 phút) † | ◆ |
| AWS CodePipeline (V2) | GitHub (qua CodeConnections) → CodeBuild → CodeDeploy | Always Free † | ◆ |
| AWS CodeDeploy | Deploy lên EC2: pull image, `alembic upgrade head`, restart, kiểm tra `/api/v1/health` | Miễn phí cho EC2 | ◆ |
| SSM Session Manager / Run Command | Vào máy không cần SSH; chạy seed, nạp lại vector store | Miễn phí | ★ |

Phương án đơn giản hơn cho CI/CD: GitHub Actions + **OIDC** (không lưu access key trong GitHub) → push ECR → SSM Run Command.

### 5.9 Quản lý chi phí

| Dịch vụ | Vai trò | Mức |
|---|---|---|
| AWS Budgets | Budget tổng + budget riêng Bedrock (mục 11) | ★ |
| Billing console — Credits / Free Tier | Theo dõi credits còn lại và số ngày Free plan | ★ |
| Cost Explorer + cost allocation tags | Chi phí theo `Project`, `Owner`, `Component` | ★ |
| Cost Anomaly Detection | Báo khi chi phí tăng bất thường | ◆ |
| Compute Optimizer / Trusted Advisor | Gợi ý right-size EC2/RDS → minh chứng tối ưu chi phí trong báo cáo | ○ |

Tổng: ★ + ◆ ≈ 30 dịch vụ khác nhau — đủ cho demo mà chưa cần mục ○; làm thêm ○ lên ~45. Không có dịch vụ nào chỉ để "trang trí".

## 6. Bẫy chi phí cần tránh

| Không dùng | Giá tham khảo | Thay bằng |
|---|---|---|
| NAT Gateway | ~$33/tháng + $0,045/GB | EC2 ở public subnet; Lambda ngoài VPC |
| Application Load Balancer | ~$16+/tháng + LCU | CloudFront → EC2 |
| VPC interface endpoint | ~$7/tháng mỗi endpoint mỗi AZ | Như trên |
| IPv4 thừa (Elastic IP không gắn, nhiều IP) | $0,005/giờ mỗi IP, kể cả khi EC2 tắt | Đúng 1 Elastic IP cho EC2 — giữ DNS origin của CloudFront ổn định khi Scheduler tắt/bật máy |
| EKS | $0,10/giờ ≈ $73/tháng chỉ control plane | Docker/ECS trên EC2 |
| OpenSearch Serverless, Kendra, SageMaker endpoint, QuickSight, ElastiCache | Từ hàng chục tới hàng trăm USD/tháng | Chroma/pgvector, Athena, CloudWatch Dashboard |
| RDS Multi-AZ, Aurora provisioned, RDS Proxy | ≥ 2× giá | Single-AZ + backup tự động |
| Log CloudWatch không đặt retention | Tích luỹ mãi | Retention 14 ngày |
| Snapshot RDS/AMI bỏ quên | Theo GB-tháng | `pg_dump` về S3/local, xoá snapshot |
| AWS Organizations, Control Tower, cờ HIPAA | **Mất Free plan và credits** | IAM user trong một tài khoản |

## 7. Ước tính chi phí (us-east-1, on-demand, 730 giờ/tháng)

| Hạng mục | Cấu hình | Chạy 24/7 | Tắt ngoài giờ (~12 giờ/ngày) |
|---|---|---|---|
| EC2 | t3.small ($0,0208/giờ) | $15,2 | $7,6 |
| EBS | gp3 20 GB | $1,6 | $1,6 |
| Public IPv4 | 1 Elastic IP (tính phí cả khi EC2 tắt) | $3,7 | $3,7 |
| RDS | db.t4g.micro Single-AZ ($0,016/giờ) + 20 GB gp3 | $14,0 | $8,2 |
| Bedrock | Nova Lite khi dev; model mạnh hơn tuần demo | $1–3 | $1–3 (+$5–15 tháng demo) |
| ECR + S3 + Amplify | | < $2 | < $2 |
| Lambda, SQS, SNS, DynamoDB, Step Functions, CloudFront, CloudWatch cơ bản | | $0 | $0 |
| **Tổng tháng thường** | | **~$36–40** | **~$22–26** |
| Tuỳ chọn tháng demo | WAF ~$7, Route 53 ~$0,5, GuardDuty sau dùng thử | +$8–10 | +$8–10 |

**6 tháng tắt ngoài giờ ≈ $140–170** (gồm tháng demo) → cần đủ 5 hoạt động để có $200. Nếu môn học ngắn hơn 6 tháng,
dồn credits cho tháng demo. Giá trên là đầu vào cho [AWS Pricing Calculator](https://calculator.aws/), không phải hoá đơn.

Tiết kiệm thêm nếu cần:
- Phát triển hằng ngày vẫn chạy **local** (`USE_MOCK_AGENT=true`, SQLite/Postgres Docker) — cloud chỉ để tích hợp và demo.
- Làm hoạt động RDS lấy $20 ở tuần 1, sau đó **dừng RDS** và chạy Postgres container trên EC2 cho tới tuần tích hợp
  (RDS tự bật lại sau 7 ngày dừng — Scheduler sẽ tắt lại).
- t4g.small thay t3.small (rẻ hơn ~20%) nếu nhóm build được image ARM trong CodeBuild.

## 8. Thay đổi code cần thiết (theo module sở hữu)

| Module | Việc | Ghi chú |
|---|---|---|
| `ai_core/` (Tuyền) | `llm.py`: nhánh `LLM_PROVIDER=bedrock` dùng `ChatBedrockConverse` (`langchain-aws`); `embeddings.py`: nhánh `EMBEDDING_PROVIDER=bedrock`; extra `aws` trong `pyproject.toml`; thêm `AWS_REGION` vào `config.py` | Không đổi `schemas.py`, `api.py`. Chạy lại golden set với từng model Bedrock, ghi kết quả vào báo cáo |
| `ai_core/` (Tuyền) | Script tải/đóng gói `vector_store` từ/lên S3 cho CodeBuild | Ingest phải chạy lại khi đổi embedding model |
| `backend/` | `Dockerfile` (python:3.11-slim, cài `./ai_core[aws]`, `uvicorn --workers 1`); entrypoint nạp Parameter Store | Không đổi API |
| `backend/` | Module `event_publisher` gọi `events:PutEvents`, **tắt khi `EVENT_BUS_NAME` rỗng**; gọi tại tick nhắc lịch (`reminder.due`) và khi tạo lịch khẩn (`appointment.urgent`) | Payload chỉ chứa ID, email người nhận, ngày — **không** chứa loại ung thư, phương pháp, nội dung hội thoại |
| `backend/` | `CORS_ORIGINS` = domain Amplify | Cấu hình |
| `frontend/` | `amplify.yml` cho monorepo (`appRoot: frontend`); biến `NEXT_PUBLIC_API_BASE_URL` | Không đổi code |
| `infra/` (mới, cả nhóm) | CDK Python: stack `network`, `data`, `app`, `events`, `observability`, `pipeline` | Thêm khối thứ 4 vào repo → viết ADR-0004 trước |
| `lambdas/` hoặc `infra/lambdas/` | `notifier` (SQS → DynamoDB dedupe → SES), `validate_guideline` | Email kèm disclaimer, chỉ nhắc "đăng nhập để xem chi tiết" |

## 9. Bảo mật và ràng buộc an toàn y tế

### 9.1 Đối chiếu ràng buộc S1–S6

| Ràng buộc | Trên AWS |
|---|---|
| S1 không chẩn đoán | Guardrail trong code giữ nguyên; Bedrock Guardrails chỉ là lớp thêm. Không dùng Textract/Comprehend Medical để đọc kết quả |
| S2 có nguồn | Kho guideline ở S3 có version (bật S3 Versioning) → truy vết bản guideline đã ingest |
| S3 red-flag ngắt luồng | `appointment.urgent` → SNS báo bác sĩ trực; không có đường AI tự trả lời ca khẩn |
| S4 bác sĩ duyệt | Notifier **chỉ** gửi nhắc lịch/xác nhận lịch; không có Lambda nào gửi brief, bản nháp hay kết luận |
| S5 bảo mật PHI | Chỉ dữ liệu giả; mã hoá at-rest (KMS) cho RDS/EBS/S3/SQS; TLS tới CloudFront; RDS private; không SSH; secret ở Parameter Store; log không chứa nội dung hội thoại (đã có trong `observability.py`); retention 14 ngày |
| S6 truyền thông cẩn trọng | Template SES có disclaimer; nội dung trung tính ("Bạn có lịch tái tầm soát đến hạn") |

### 9.2 Mạng

- SG `ec2-app`: inbound 80 chỉ từ prefix list `com.amazonaws.global.cloudfront.origin-facing`; không mở 22.
- SG `rds`: inbound 5432 chỉ từ SG `ec2-app`. RDS `publicly_accessible=false`, parameter `rds.force_ssl=1`.
- Tuỳ chọn: CloudFront gắn header bí mật `X-Origin-Verify`, reverse proxy trên EC2 từ chối request thiếu header.

### 9.3 Tài khoản cho thành viên (không dùng Organizations)

- Root: MFA, không dùng hằng ngày, không tạo access key.
- IAM user cho từng người, bắt buộc MFA. Group: `oncoscreen-admins` (1–2 người), `oncoscreen-devs` (PowerUserAccess +
  permission boundary), `oncoscreen-readonly` (giảng viên chấm bài).
- Permission boundary chặn tài nguyên đắt, ví dụ:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Deny", "Action": "*", "Resource": "*",
      "Condition": { "StringNotEquals": { "aws:RequestedRegion": ["us-east-1"] } } },
    { "Effect": "Deny", "Action": ["ec2:CreateNatGateway", "elasticloadbalancing:CreateLoadBalancer",
                                   "eks:CreateCluster", "aoss:CreateCollection", "sagemaker:CreateEndpoint"],
      "Resource": "*" },
    { "Effect": "Deny", "Action": "ec2:RunInstances", "Resource": "arn:aws:ec2:*:*:instance/*",
      "Condition": { "StringNotEquals": { "ec2:InstanceType": ["t3.micro", "t3.small", "t4g.small"] } } },
    { "Effect": "Deny", "Action": "rds:CreateDBInstance", "Resource": "*",
      "Condition": { "StringNotEquals": { "rds:DatabaseClass": ["db.t4g.micro", "db.t3.micro"] } } }
  ]
}
```

Lưu ý: dịch vụ toàn cục (IAM, CloudFront, Route 53, Budgets) gọi qua `us-east-1` nên vẫn qua được điều kiện region;
kiểm tra lại bằng IAM Policy Simulator trước khi gán.

## 10. Lộ trình triển khai

| Tuần | Việc | Phụ trách chính | Dịch vụ |
|---|---|---|---|
| 0 | Chạy local ổn định end-to-end; thống nhất region, quy ước tên/tag; viết ADR-0004 | Cả nhóm | — |
| 1 | Tạo tài khoản Free plan; root MFA; **Budget trước tiên**; Cost Anomaly Detection; CloudTrail; IAM user/group/boundary; 5 hoạt động lấy credits | Tích hợp | Budgets, IAM, CloudTrail, EC2, RDS, Lambda, Bedrock |
| 2 | VPC, RDS, EC2 + Docker, ECR, Parameter Store; backend `USE_MOCK_AGENT=true`; CloudFront; Amplify; seed dữ liệu giả → **demo được online** | Backend + Frontend | VPC, EC2, ECR, RDS, SSM, CloudFront, ACM, Amplify |
| 3 | Bedrock provider + embeddings; ingest bằng CodeBuild → S3; chạy golden set, chọn model | AI Core | Bedrock, CodeBuild, S3 |
| 4 | EventBridge bus, SQS + DLQ, Lambda notifier, SES, SNS, DynamoDB dedupe; Scheduler bật/tắt EC2 + RDS | Backend | EventBridge, SQS, Lambda, SES, SNS, DynamoDB, Scheduler |
| 5 | CloudWatch metric filter/alarm/dashboard, X-Ray, RUM; Step Functions pipeline kho tri thức; Firehose → S3 → Athena | AI Core + Frontend | CloudWatch, X-Ray, Step Functions, Firehose, Glue, Athena |
| 6 | CodePipeline/CodeDeploy; hoàn thiện CDK; diễn tập `cdk destroy` + dựng lại; bật WAF, GuardDuty, Security Hub, Config cho tháng demo | Cả nhóm | CodePipeline, CodeDeploy, CloudFormation, WAF, GuardDuty |
| Demo | Đóng băng cấu hình; chụp dashboard, Cost Explorer, kiến trúc | Cả nhóm | |
| Sau demo | `pg_dump` + export báo cáo; xoá stack; kiểm tra Billing không còn tài nguyên chạy | Tích hợp | |

## 11. Kiểm soát chi phí — checklist

- [ ] Budget tháng $30, cảnh báo 50/80/100% (thực tế và dự báo) tới email nhóm. Trong *Advanced options* **bỏ chọn
      Credits** để budget đo chi phí thật — nếu tính cả credits, chi phí ròng luôn $0 và cảnh báo không bao giờ kích hoạt.
- [ ] Budget riêng cho Bedrock $10/tháng.
- [ ] Bật Free Tier usage alerts trong Billing preferences; một người xem trang Credits mỗi tuần.
- [ ] Tag mọi tài nguyên `Project=oncoscreen`, `Owner=<tên>`, `Component=<frontend|backend|ai|infra>`; kích hoạt cost allocation tags.
- [ ] EventBridge Scheduler tắt EC2 + RDS lúc 23:00, bật lúc 08:00 (giờ Việt Nam).
- [ ] ECR lifecycle (giữ 5 image), S3 lifecycle cho `datalake/`, CloudWatch retention 14 ngày.
- [ ] Dev dùng `USE_MOCK_AGENT=true` hoặc Nova Micro/Lite; model đắt chỉ dùng tuần demo.
- [ ] Không để snapshot, Elastic IP, volume rời sau khi xoá stack.
- [ ] 1 tháng trước khi hết 6 tháng: quyết định nâng Paid plan hay để tài khoản đóng; export mọi thứ cần giữ.

## 12. Phương án B (thử nghiệm so sánh): backend serverless

Dựng song song 1–2 tuần để có số liệu "EC2 vs Lambda" cho báo cáo, **không thay phương án chính**:

- Backend đóng gói container image cho Lambda + AWS Lambda Web Adapter (FastAPI không đổi), trước là API Gateway HTTP API.
- APScheduler tắt (cần cờ cấu hình) → EventBridge Scheduler gọi tick nhắc lịch.
- Lambda phải vào VPC để tới RDS → cần Bedrock VPC endpoint (~$7/tháng) hoặc NAT; hoặc Aurora Serverless v2
  (scale về 0) + Data API (driver SQLAlchemy kém ổn định).
- Giới hạn 30 giây của API Gateway với Copilot brief nhiều bước; cold start do import LangGraph/chromadb.
- Đo: p50/p95 độ trễ, cold start, chi phí/1.000 request, công sức vận hành.

## 13. Phụ lục: biến môi trường trên AWS

| Biến | Nơi lưu | Giá trị trên AWS |
|---|---|---|
| `DATABASE_URL` | Parameter Store SecureString | `postgresql+psycopg://…@<rds-endpoint>:5432/oncoscreen?sslmode=require` |
| `SECRET_KEY` | Parameter Store SecureString | Chuỗi ngẫu nhiên ≥ 32 byte |
| `LLM_PROVIDER` / `LLM_MODEL` | Parameter Store | `bedrock` / model ID hoặc inference profile chọn trong console Bedrock |
| `LLM_API_KEY` | — | Bỏ: dùng IAM role của EC2 |
| `EMBEDDING_PROVIDER` / `EMBEDDING_MODEL` | Parameter Store | `bedrock` / Titan Text Embeddings V2 |
| `USE_MOCK_AGENT` | Parameter Store | `false` (tuần 2 để `true`) |
| `CORS_ORIGINS` | Parameter Store | `https://<branch>.<app-id>.amplifyapp.com` |
| `EVENT_BUS_NAME` | Parameter Store | `oncoscreen` (rỗng = tắt phát sự kiện) |
| `AWS_REGION` | Biến môi trường container | `us-east-1` |
| `NEXT_PUBLIC_API_BASE_URL` | Amplify environment variables | `https://<distribution>.cloudfront.net/api/v1` |

## Nguồn tham khảo

- [Chọn Free plan/Paid plan](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html) ·
  [Hoạt động nhận thêm credits](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans-activities.html) ·
  [Điều khoản Free Tier](https://aws.amazon.com/free/terms) · [Trang Free Tier](https://aws.amazon.com/free/) ·
  [Free Tier serverless](https://aws.amazon.com/free/serverless/)
- [EC2 instance type đủ điều kiện Free Tier](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html) —
  kiểm tra: `aws ec2 describe-instance-types --filters Name=free-tier-eligible,Values=true`
- [CloudFront flat-rate plans (không áp dụng cho tài khoản Free Tier)](https://docs.aws.amazon.com/PricingPlanManager/latest/UserGuide/plans.html)
- [App Runner ngừng nhận khách hàng mới](https://docs.aws.amazon.com/apprunner/latest/dg/apprunner-availability-change.html)
- [Bảng giá Bedrock](https://aws.amazon.com/bedrock/pricing/) · [AWS Pricing Calculator](https://calculator.aws/)
- Kế hoạch trước: `Cloud-Course/docs/aws-deployment.md` (Smart Parking)
