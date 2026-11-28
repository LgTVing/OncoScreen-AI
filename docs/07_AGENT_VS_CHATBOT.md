# 07 — OncoScreen AI khác chatbot thông thường ở điểm nào?

## Tóm tắt

OncoScreen AI là prototype **trợ lý hành trình tầm soát ung thư** cho một bệnh viện, gồm hai agent dùng chung một lõi tri thức:
**Navigator** cho người dân (chưa cần tài khoản) và **Clinical Copilot** cho bác sĩ. Hệ thống không chẩn đoán, không đọc kết quả
xét nghiệm và không thay thế bác sĩ.

Khác biệt với chatbot hỏi đáp thông thường nằm ở **quy trình nhiều bước có trạng thái**, **quyết định y khoa do luật có nguồn đưa ra**
(LLM chỉ diễn giải), **hồ sơ xuyên suốt** nối các lần tương tác, và **bác sĩ duyệt (HITL)** trước khi bất kỳ kế hoạch cá nhân nào tới
bệnh nhân. Điều đó không có nghĩa hệ thống hiểu biết rộng hơn hay luôn đúng hơn một chatbot tổng quát.

## Khác nhau ở cách xử lý

| Khía cạnh | Chatbot hỏi đáp thông thường | OncoScreen AI |
|---|---|---|
| Mục tiêu | Trả lời hội thoại theo yêu cầu chung | Dẫn người dùng qua hành trình: tìm hiểu → đặt lịch → khám → theo dõi |
| Dữ liệu đầu vào | Nội dung người dùng gõ | Intake có cấu trúc (tuổi, giới, tiền sử gia đình, hút thuốc, viêm gan…) tích luỹ qua các lượt + hồ sơ xuyên suốt (`record_events`) |
| Cách tạo khuyến nghị | Mô hình sinh từ kiến thức đã học | **Eligibility engine** (luật trong `screening_rules.json`) tính đối tượng, phương pháp, tuổi bắt đầu, chu kỳ; mỗi mục trỏ tới một mục guideline cụ thể. LLM chỉ diễn giải, không được thêm/bớt mục hay đổi con số |
| Kiểm soát y tế | Phụ thuộc chính sách của chatbot | Red-flag bằng luật chạy **trước** mọi bước LLM/RAG; từ chối yêu cầu chẩn đoán/đọc kết quả/điều trị; guard đầu ra (ngôn ngữ chẩn đoán, trích dẫn, con số); disclaimer bắt buộc |
| Trạng thái | Tập trung vào cuộc trò chuyện | Phiên tư vấn, lịch hẹn (ưu tiên khẩn khi có red-flag), lần khám, kế hoạch đã duyệt, nhắc lịch tái tầm soát |
| Kết quả cho bệnh nhân | Xuất hiện ngay trong cuộc trò chuyện | Navigator chỉ đưa gợi ý **theo nhóm** có nguồn; kế hoạch **cá nhân** chỉ hiện khi bác sĩ đã duyệt; bệnh nhân không bao giờ thấy brief/bản nháp |

Đây là so sánh về thiết kế và phạm vi của prototype, không phải đánh giá mọi chatbot.

## Agent có Human-in-the-Loop (HITL) không?

Có, HITL nằm ở giai đoạn khám:

1. Người dân hỏi Navigator, nhận gợi ý theo nhóm có nguồn; nếu cần thì tạo tài khoản (phiên tư vấn được gắn, hồ sơ điền sẵn) và đặt lịch.
2. Bác sĩ xác nhận lịch, bấm **Bắt đầu khám** → Copilot dựng **brief** từ hồ sơ xuyên suốt: mỗi dữ kiện trỏ về `event_id`, kèm gợi ý
   guideline, câu hỏi cần làm rõ, khoảng trống dữ liệu và **bản nháp kế hoạch không có ngày hẹn** (ca có red-flag thì không soạn).
3. Bác sĩ hỏi Copilot (câu trả lời có trích dẫn guideline hoặc `record:<event_id>`), khám, sửa kế hoạch, điền ngày hẹn, viết kết luận.
4. **Finalize**: kế hoạch bác sĩ sửa vẫn phải qua guardrail (có nguồn, không ngôn ngữ chẩn đoán); khác bản nháp thì ghi audit before/after.
5. Chỉ sau finalize bệnh nhân mới thấy kết luận + kế hoạch; reminder sinh cho mục có ngày; bệnh nhân hỏi đáp trong phạm vi kế hoạch.

AI không tự quyết định kế hoạch cuối cùng. HITL vẫn phụ thuộc vào việc bác sĩ thực sự xem xét nội dung — chỉ số
`plans_edited_by_doctor` trên dashboard giúp đo mức độ bản nháp cần sửa.

## Hệ thống giảm hallucination bằng cách nào?

Không cơ chế nào bảo đảm loại bỏ hoàn toàn hallucination. Các lớp đang chạy (chi tiết: [`05_AGENT_RELIABILITY.md`](05_AGENT_RELIABILITY.md)):

- **Luật trước, LLM sau:** mốc tuổi, chu kỳ, red-flag, điều hướng do luật quyết định.
- **RAG lai** (BM25 + vector + RRF) có lọc giới/tuổi; thiếu vector store thì hạ về BM25 thay vì lỗi.
- **Structured output + whitelist trích dẫn:** LLM chỉ được trích nguồn có trong tập đã truy xuất.
- **Numeric grounding:** con số trong câu trả lời phải có trong nguồn/gợi ý/hồ sơ/lời người dùng.
- **Abstain:** thiếu nguồn → `insufficient_evidence=true`, nói rõ chưa đủ thông tin, khuyên hỏi bác sĩ.
- **Fail-safe:** LLM lỗi, treo hoặc vi phạm guard → câu trả lời mẫu xác định dựng từ luật + nguồn.
- **Copilot:** dữ kiện không trỏ được về `event_id` có thật bị loại khỏi brief.

Các lớp này giảm rủi ro nhưng không bảo đảm nguồn luôn đầy đủ, hiện hành hay được truy xuất đúng. Bộ trích xuất và red-flag dựa trên
luật vẫn có thể bỏ sót cách diễn đạt lạ. Bác sĩ cần kiểm tra nội dung và nguồn trước khi duyệt.

## Giới hạn hiện tại

- Kho guideline đang dùng (`ai_core/data/guidelines/`) có 8 bản tóm tắt (USPSTF, WHO, AASLD), tất cả `review_status: draft`, chưa có
  hướng dẫn tầm soát của Bộ Y tế. Bộ `vinh-data/` lớn hơn nhưng chưa được tích hợp — xem [`08_KNOWLEDGE_DATA.md`](08_KNOWLEDGE_DATA.md).
- Kết quả eval 100% hiện tại đo trên MockAgent (40 ca); chưa đo trên agent thật với bộ ca lớn có bác sĩ gán nhãn.
- Prototype chạy local; chưa có đánh giá lâm sàng hay chứng nhận phần mềm y tế.
- Nhắc lịch là mô phỏng trong ứng dụng; chưa tích hợp HIS/EMR, SMS, Zalo hay email.
- Khi dùng LLM bên ngoài chỉ dùng hồ sơ giả; production cần LLM đặt trong hạ tầng bệnh viện hoặc có thoả thuận xử lý dữ liệu.

## Tham khảo nội bộ

- [Tổng quan dự án](00_OVERVIEW.md) · [Kiến trúc](01_ARCHITECTURE.md) · [Luồng nghiệp vụ](02_BUSINESS_FLOW.md)
- [Độ tin cậy của agent](05_AGENT_RELIABILITY.md) · [Hướng dẫn tích hợp](guides/GUIDE_INTEGRATION.md)
- [API contract và quy tắc HITL](protocols/API_CONTRACT.md)
