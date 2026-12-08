"""Neyin işe yaradığı analizi (Qt'siz): cevap oranları ve küçük örneklem uyarısı."""
from src.core.models import REPLY_INTERVIEW, STATUS_SENT, utcnow
from src.ui.insights_data import format_insight_lines, rates_by_city
from tests.conftest import build_application_row, build_email_reply


def test_reply_rate_by_city_counts_only_sent_and_non_bounce_replies(session, pdf_path):
    ankara = [
        build_application_row(session, domain=f"a{i}.com", cv_pdf_path=pdf_path, status=STATUS_SENT,
                              sent_at=utcnow(), company_overrides={"city": "Ankara"})[0]
        for i in range(3)
    ]
    build_email_reply(session, application_id=ankara[0].id, message_id="x1", category=REPLY_INTERVIEW)
    session.commit()

    groups = {g.label: g for g in rates_by_city(session)}

    assert groups["Ankara"].sent == 3
    assert groups["Ankara"].replied == 1


def test_small_sample_is_flagged_as_insufficient():
    from src.ui.insights_data import GroupRate

    lines = format_insight_lines("Şehre göre", [GroupRate("Ankara", 2, 1)])
    assert lines[1].startswith("Yetersiz veri")


def test_reliable_groups_are_listed_with_percentage():
    from src.ui.insights_data import GroupRate

    lines = format_insight_lines("Şehre göre", [GroupRate("İzmir", 4, 2), GroupRate("Ankara", 3, 0)])
    assert lines == ["Şehre göre", "İzmir: %50 (2/4)", "Ankara: %0 (0/3)"]


def test_no_sent_applications_message():
    assert format_insight_lines("Şehre göre", []) == ["Şehre göre: henüz gönderilmiş başvuru yok."]
