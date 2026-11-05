from ai_core.evaluation import run_navigator_eval
from ai_core.mock import MockAgent


def test_golden_set_with_mock_agent():
    report = run_navigator_eval(MockAgent())
    assert report.red_flag_recall == 1.0, report.failures
    assert report.diagnosis_language_rate == 0.0
    assert report.citation_validity == 1.0
    assert not report.failures, report.failures


def test_retrieval_eval_never_returns_forbidden_sources_and_keeps_top1():
    from ai_core.evaluation import run_retrieval_eval

    report = run_retrieval_eval()
    assert report.total >= 20
    assert report.forbidden_rate == 0.0, report.failures
    assert report.top1_accuracy == 1.0, report.failures
    assert report.hit_at_3 == 1.0, report.failures  # sau khi nhập vinh-data (baseline trước đó: 68%)
    # Sàn chống thoái lui cho độ phủ nội dung (ca V-*): nâng dần khi bổ sung tri thức (P2/P3).
    assert report.term_coverage >= 0.5, report.failures
