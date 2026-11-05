"""P3: viết tắt, nhận diện loại ung thư trong câu hỏi, từ đồng nghĩa cho truy xuất."""

from ai_core.text import expand_abbreviations, expand_synonyms, mentioned_cancer_types


def test_common_abbreviations_are_expanded():
    assert expand_abbreviations("Mình nữ, 45t, mẹ bị K vú") == "Mình nữ, 45 tuổi, mẹ bị ung thư vú"
    assert expand_abbreviations("Tôi nam 40t, bị VGB") == "Tôi nam 40 tuổi, bị viêm gan B"
    assert expand_abbreviations("BYT hướng dẫn sàng lọc CTC") == "Bộ Y tế hướng dẫn sàng lọc cổ tử cung"
    assert expand_abbreviations("XN PSA ở VN") == "xét nghiệm PSA ở Việt Nam"


def test_lowercase_k_is_not_cancer():
    # Trong chat "k" thường là "không": không được biến thành "ung thư" (sẽ sinh tiền sử/red-flag giả).
    assert expand_abbreviations("k biết có sao k") == "k biết có sao k"


def test_cancer_topic_detection_uses_diacritics_to_avoid_false_matches():
    assert mentioned_cancer_types("Nội soi đại tràng có đau không?") == {"colorectal"}
    assert mentioned_cancer_types("chup nhu anh co dau khong") == {"breast"}
    assert mentioned_cancer_types("Chụp CT liều thấp có hại không?") == {"lung"}
    assert mentioned_cancer_types("viem gan b nen sieu am gan") == {"liver"}
    assert mentioned_cancer_types("Nhà tôi ở gần bệnh viện, vụ này thế nào?") == set()  # "gần" ≠ gan, "vụ" ≠ vú
    assert mentioned_cancer_types("Tôi nên tầm soát những gì?") == set()


def test_synonyms_bridge_lay_terms_to_document_terms():
    q = expand_synonyms("Chụp CT có hại vì tia xạ không?")
    assert "tác hại" in q and "bức xạ" in q and q.startswith("Chụp CT có hại")
    assert expand_synonyms("FIT có hay báo sai không?").endswith("dương tính giả")
    assert expand_synonyms("Bao giờ nên nội soi?") == "Bao giờ nên nội soi?"


def test_navigator_understands_abbreviated_family_history_and_hepatitis():
    from ai_core.agents.navigator import NavigatorAgent
    from ai_core.schemas import IntakeProfile

    agent = NavigatorAgent(use_llm=False, dense=False)
    breast = agent.run(message="Mình nữ, 45t, mẹ bị K vú", answers=[], intake=IntakeProfile(), history=[])
    assert breast.intake.age == 45 and [c.value for c in breast.intake.family_history] == ["breast"]
    liver = agent.run(message="Tôi nam 40t, bị VGB mấy năm nay", answers=[], intake=IntakeProfile(), history=[])
    assert liver.intake.hepatitis_b_or_c and "liver" in {s.cancer_type.value for s in liver.suggestions}


def test_explanation_questions_are_detected():
    from ai_core.text import is_explanation_question

    assert is_explanation_question("Nội soi đại tràng có đau không, cần chuẩn bị gì?")
    assert is_explanation_question("chup ct lieu thap co hai khong")
    assert not is_explanation_question("Bao lâu thì phải nội soi đại tràng một lần?")
    assert not is_explanation_question("Ai cần chụp CT phổi liều thấp?")


def test_template_reply_answers_procedure_question_with_content_not_a_heading():
    from ai_core.agents.navigator import NavigatorAgent
    from ai_core.schemas import IntakeProfile

    reply = NavigatorAgent(use_llm=False, dense=False).run(
        message="Nội soi đại tràng có đau không, cần chuẩn bị gì?", answers=[], intake=IntakeProfile(), history=[]
    )
    assert "colorectal_oncoscreen_2026_procedure" in {s.doc_id for s in reply.sources}
    assert "## " not in reply.reply  # trước đây chỉ in dòng tiêu đề của chunk thay cho nội dung
    assert "bản tóm tắt tham khảo do AI biên soạn" in reply.reply  # cảnh báo hiển thị cùng tên nguồn
