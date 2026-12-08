"""Başvuru serisi ve rozetler (Qt'siz)."""
from datetime import date, time, timedelta

from src.core.models import STATUS_SENT
from src.ui.streak_data import build_streak, current_streak, format_streak_lines
from src.core.timeutil import combine_istanbul, to_naive_utc
from tests.conftest import build_application_row

TODAY = date(2026, 12, 8)


def _at(day: date):
    return to_naive_utc(combine_istanbul(day, time(12, 0)))


def test_streak_counts_consecutive_days_ending_today(session, pdf_path):
    for i, dom in enumerate(["s1.com", "s2.com", "s3.com"]):
        build_application_row(session, domain=dom, cv_pdf_path=pdf_path, status=STATUS_SENT,
                              sent_at=_at(TODAY - timedelta(days=i)))
    session.commit()
    assert current_streak(session, TODAY) == 3


def test_streak_survives_today_without_sends_but_breaks_on_gap(session, pdf_path):
    build_application_row(session, domain="g1.com", cv_pdf_path=pdf_path, status=STATUS_SENT,
                          sent_at=_at(TODAY - timedelta(days=1)))
    build_application_row(session, domain="g2.com", cv_pdf_path=pdf_path, status=STATUS_SENT,
                          sent_at=_at(TODAY - timedelta(days=3)))  # 2. gün boşluk
    session.commit()
    assert current_streak(session, TODAY) == 1


def test_badges_for_first_send_and_milestones(session, pdf_path):
    build_application_row(session, domain="b1.com", cv_pdf_path=pdf_path, status=STATUS_SENT, sent_at=_at(TODAY))
    session.commit()
    streak = build_streak(session, TODAY)
    assert streak.total_sent == 1
    assert "1 gönderim" in streak.badges
    assert "10 gönderim" not in streak.badges


def test_format_lines_when_empty(session):
    lines = format_streak_lines(build_streak(session, TODAY))
    assert lines[0] == "Seri: henüz yok"
    assert lines[2] == "Rozetler: henüz yok"
