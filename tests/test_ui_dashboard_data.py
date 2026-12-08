"""src/ui/dashboard_data.py testleri (Qt YOK -- saf Python, widget gerektirmez)."""
from src.core.models import (
    REPLY_BOUNCE,
    REPLY_INTERVIEW,
    STATUS_QUEUED,
    STATUS_SENT,
)
from src.ui.dashboard_data import (
    format_company_lines,
    format_reply_lines,
    format_status_lines,
    load_dashboard_stats,
)
from tests.conftest import build_application_row, build_company, build_email_reply


def test_load_dashboard_stats_empty_database_has_no_data(session):
    stats = load_dashboard_stats(session)

    assert stats.total_companies == 0
    assert stats.has_data is False


def test_load_dashboard_stats_counts_companies_with_and_without_email(session):
    session.add(build_company(domain="a.com", email="ik@a.com", email_is_role=True))
    session.add(build_company(domain="b.com", email=None))
    session.commit()

    stats = load_dashboard_stats(session)

    assert stats.total_companies == 2
    assert stats.companies_with_email == 1
    assert stats.has_data is True


def test_load_dashboard_stats_counts_application_status(session, pdf_path):
    build_application_row(session, domain="a.com", cv_pdf_path=pdf_path, status=STATUS_QUEUED)
    build_application_row(session, domain="b.com", cv_pdf_path=pdf_path, status=STATUS_SENT)
    session.commit()

    stats = load_dashboard_stats(session)

    assert stats.status_counts[STATUS_QUEUED] == 1
    assert stats.status_counts[STATUS_SENT] == 1


def test_load_dashboard_stats_excludes_test_mode_sends(session, pdf_path):
    """Test modu Application kaydına hiç dokunmuyor (bkz. smtp_sender.py) -- bu yüzden hiçbir
    başvuru "queued" dışında bir duruma geçmemişse test gönderimleri istatistiğe hiç girmez."""
    build_application_row(session, domain="a.com", cv_pdf_path=pdf_path, status=STATUS_QUEUED)
    session.commit()

    stats = load_dashboard_stats(session)

    assert stats.status_counts[STATUS_SENT] == 0
    assert stats.status_counts[STATUS_QUEUED] == 1


def test_load_dashboard_stats_counts_reply_categories(session, pdf_path):
    application, _ = build_application_row(session, domain="a.com", cv_pdf_path=pdf_path)
    build_email_reply(
        session, application_id=application.id, message_id="<r1@a.com>", category=REPLY_INTERVIEW
    )
    build_email_reply(
        session, application_id=application.id, message_id="<r2@a.com>", category=REPLY_BOUNCE
    )
    session.commit()

    stats = load_dashboard_stats(session)

    assert stats.reply_counts[REPLY_INTERVIEW] == 1
    assert stats.reply_counts[REPLY_BOUNCE] == 1


def test_format_lines_include_turkish_labels(session, pdf_path):
    build_application_row(session, domain="a.com", cv_pdf_path=pdf_path, status=STATUS_SENT)
    session.commit()

    stats = load_dashboard_stats(session)

    assert any("Toplam şirket" in line for line in format_company_lines(stats))
    assert any("gönderildi" in line for line in format_status_lines(stats))
    assert any("Mülakat/Olumlu" in line for line in format_reply_lines(stats))


def test_count_stages_groups_known_unknown_and_none():
    from src.ui.dashboard_data import count_stages, format_stage_lines

    counts = count_stages(["interview_planned", "offer", "offer", "out", "other", None, None, "bilinmeyen"])
    assert counts == {"interview_planned": 1, "offer": 2, "out": 1, "other": 2, None: 2}
    assert format_stage_lines(counts) == [
        "Görüşme planlandı: 1",
        "Teklif: 2",
        "Elendi: 1",
        "Diğer: 2",
        "Yok: 2",
    ]
    assert sum(count_stages([]).values()) == 0


def test_load_stage_counts_reads_application_stage(session, pdf_path):
    from src.ui.dashboard_data import load_stage_counts
    from tests.conftest import build_application_row

    build_application_row(session, domain="a.com", cv_pdf_path=pdf_path, stage="offer")
    build_application_row(session, domain="b.com", cv_pdf_path=pdf_path)
    session.commit()

    counts = load_stage_counts(session)
    assert counts["offer"] == 1
    assert counts[None] == 1


def test_load_today_todo_counts_queue_followups_and_unclassified(session, pdf_path):
    from datetime import timedelta

    from src.core.models import CLASSIFIED_BY_USER, REPLY_PENDING, utcnow
    from src.ui.dashboard_data import format_today_lines, load_today_todo

    build_application_row(session, domain="q.com", cv_pdf_path=pdf_path)  # onay bekleyen
    old, _ = build_application_row(
        session, domain="old.com", cv_pdf_path=pdf_path, status=STATUS_SENT,
        sent_at=utcnow() - timedelta(days=30),
    )
    replied, _ = build_application_row(
        session, domain="rep.com", cv_pdf_path=pdf_path, status=STATUS_SENT,
        sent_at=utcnow() - timedelta(days=30),
    )
    build_email_reply(session, application_id=replied.id, message_id="m1")  # pending, otomatik
    build_email_reply(
        session, application_id=replied.id, message_id="m2", classified_by=CLASSIFIED_BY_USER,
        category=REPLY_PENDING,
    )
    session.commit()

    todo = load_today_todo(session)
    assert todo.queued_for_approval == 1
    assert todo.followups_due == 1  # yalnızca old.com; rep.com cevap aldı
    assert todo.unclassified_replies == 1
    assert todo.total == 3
    assert format_today_lines(todo)[0] == "Onay bekleyen başvuru: 1"


def test_load_today_todo_empty(session):
    from src.ui.dashboard_data import load_today_todo

    assert load_today_todo(session).total == 0
