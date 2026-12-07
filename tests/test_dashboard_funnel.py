"""Başvuru hunisi (Qt'siz): seed edilmiş veriyle salt okunur sayımlar."""
from datetime import timedelta

from src.core.models import REPLY_BOUNCE, REPLY_INTERVIEW, STATUS_SENT, BlockedDomain, utcnow
from src.ui.dashboard_data import FunnelStats, format_funnel_lines, load_funnel_stats
from tests.conftest import build_application_row, build_email_reply


def test_load_funnel_stats_counts(session, pdf_path):
    now = utcnow()
    a, _ = build_application_row(
        session, domain="a.com", cv_pdf_path=pdf_path, status=STATUS_SENT, sent_at=now - timedelta(days=2)
    )
    b, _ = build_application_row(
        session, domain="b.com", cv_pdf_path=pdf_path, status=STATUS_SENT, sent_at=now - timedelta(days=20),
        bounced_at=now,
    )
    build_application_row(session, domain="c.com", cv_pdf_path=pdf_path)
    session.add(BlockedDomain(domain="x.com"))
    session.commit()
    build_email_reply(session, application_id=a.id, message_id="m1", category=REPLY_INTERVIEW)
    build_email_reply(session, application_id=b.id, message_id="m2", category=REPLY_BOUNCE)
    session.commit()

    funnel = load_funnel_stats(session, now=now)

    assert funnel == FunnelStats(
        sent=2, replied=1, bounced=1, blocked_domains=1, sent_last_7_days=1
    )


def test_format_funnel_lines() -> None:
    lines = format_funnel_lines(FunnelStats(5, 2, 1, 3, 4))
    assert lines == [
        "Gönderilen: 5",
        "Cevap gelen: 2",
        "Geri dönen (teslim edilemeyen): 1",
        "Engelli alan adı: 3",
        "Son 7 günde gönderilen: 4",
    ]
