"""Yeni cevap sayımı (Qt'siz): ilk çalıştırma sessiz, sonra yalnızca yeni cevaplar."""
from src.core.models import STATUS_SENT, utcnow
from src.core.settings import KEY_LAST_SEEN_REPLY_ID, get_setting
from src.ui.reply_notify import count_new_replies, format_notification
from tests.conftest import build_application_row, build_email_reply


def test_first_run_is_silent_and_marks_existing_replies_seen(session, pdf_path):
    app, _ = build_application_row(session, domain="n1.com", cv_pdf_path=pdf_path, status=STATUS_SENT, sent_at=utcnow())
    session.commit()
    build_email_reply(session, application_id=app.id, message_id="old1")
    session.commit()

    assert count_new_replies(session) == 0
    assert get_setting(session, KEY_LAST_SEEN_REPLY_ID) >= 1


def test_only_replies_after_last_seen_are_counted(session, pdf_path):
    app, _ = build_application_row(session, domain="n2.com", cv_pdf_path=pdf_path, status=STATUS_SENT, sent_at=utcnow())
    session.commit()
    build_email_reply(session, application_id=app.id, message_id="seen")
    session.commit()
    count_new_replies(session)  # ilk çalıştırma: görüldü say

    build_email_reply(session, application_id=app.id, message_id="new1")
    build_email_reply(session, application_id=app.id, message_id="new2")
    session.commit()

    assert count_new_replies(session) == 2
    assert count_new_replies(session) == 0  # tekrar sayılmaz


def test_notification_text_in_turkish():
    assert format_notification(1) == "Yeni bir cevap geldi."
    assert format_notification(3) == "3 yeni cevap geldi."
