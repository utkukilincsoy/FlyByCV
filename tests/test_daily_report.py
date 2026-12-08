"""Gün raporu (Qt'siz): seçilen Türkiye gününde sayımlar ve metin."""
from datetime import date, datetime

from src.core.models import REPLY_INTERVIEW, STATUS_SENT, utcnow
from src.core.timeutil import combine_istanbul, to_naive_utc
from src.ui.daily_report import DailyReport, build_daily_report, format_daily_report_lines
from tests.conftest import build_application_row, build_email_reply

DAY = date(2026, 12, 8)


def _utc_at(day: date, hour: int, minute: int = 0) -> datetime:
    """Türkiye saatiyle verilen anın naive UTC karşılığı."""
    from datetime import time

    return to_naive_utc(combine_istanbul(day, time(hour, minute)))


def test_counts_only_what_happened_on_the_selected_istanbul_day(session, pdf_path):
    morning = _utc_at(DAY, 9)
    previous_day = _utc_at(date(2026, 12, 7), 23, 30)
    a, _ = build_application_row(
        session, domain="a.com", cv_pdf_path=pdf_path, status=STATUS_SENT, sent_at=morning
    )
    build_application_row(
        session, domain="b.com", cv_pdf_path=pdf_path, status=STATUS_SENT, sent_at=previous_day
    )
    build_application_row(session, domain="c.com", cv_pdf_path=pdf_path, bounced_at=morning)
    build_application_row(session, domain="d.com", cv_pdf_path=pdf_path, test_sent_at=morning)
    session.commit()
    build_email_reply(session, application_id=a.id, message_id="m1", category=REPLY_INTERVIEW)
    build_email_reply(session, application_id=a.id, message_id="m2")
    session.commit()
    # Reply'lerin received_at'i Türkiye gününe göre; test için elle ayarla
    from sqlmodel import select

    from src.core.models import EmailReply

    replies = session.exec(select(EmailReply)).all()
    for reply in replies:
        reply.received_at = morning
        session.add(reply)
    session.commit()

    report = build_daily_report(session, DAY)

    assert report == DailyReport(
        day=DAY, sent=1, test_sent=1, bounced=1, replies=2, interview_replies=1
    )


def test_empty_day_gives_zero_counts(session):
    report = build_daily_report(session, DAY)
    assert report == DailyReport(day=DAY, sent=0, test_sent=0, bounced=0, replies=0, interview_replies=0)


def test_format_in_test_mode_shows_only_test_mail_line():
    report = DailyReport(day=DAY, sent=0, test_sent=3, bounced=0, replies=1, interview_replies=0)
    lines = format_daily_report_lines(report, test_mode=True)
    assert lines[0] == "Gün raporu — 08.12.2026"
    assert lines[1] == "Test maili gönderildi: 3 (yalnızca kendi adresine)"
    assert lines[3] == "Gelen cevap: 1 (mülakat: 0)"


def test_format_in_real_mode_shows_sent_line():
    report = DailyReport(day=DAY, sent=4, test_sent=0, bounced=1, replies=2, interview_replies=1)
    lines = format_daily_report_lines(report, test_mode=False)
    assert lines[1] == "Gönderilen başvuru: 4"
    assert lines[2] == "Teslim edilemeyen: 1"
    assert lines[3] == "Gelen cevap: 2 (mülakat: 1)"


def test_weekly_report_sums_seven_istanbul_days(session, pdf_path):
    from src.ui.daily_report import build_weekly_report, format_weekly_report_lines

    end = date(2026, 12, 8)
    inside = _utc_at(date(2026, 12, 2), 10)  # 7 günün ilki
    outside = _utc_at(date(2026, 12, 1), 10)  # kapsam dışı
    build_application_row(session, domain="h1.com", cv_pdf_path=pdf_path, status=STATUS_SENT, sent_at=inside)
    build_application_row(session, domain="h2.com", cv_pdf_path=pdf_path, status=STATUS_SENT, sent_at=outside)
    session.commit()

    weekly = build_weekly_report(session, end, days=7)

    assert weekly.start == date(2026, 12, 2)
    assert weekly.sent == 1
    lines = format_weekly_report_lines(weekly, test_mode=False)
    assert lines[0] == "Son 7 gün — 02.12–08.12.2026"
    assert lines[1] == "Gönderilen başvuru: 1"
