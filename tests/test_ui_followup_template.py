"""Takip taslağı: saf şablon fonksiyonu + panodaki kopyalama düğmesi."""
from datetime import datetime

from PySide6.QtWidgets import QApplication

from src.ui.followup_template import build_followup_draft
from src.ui.queue_data import ApplicationRow
from src.ui.queue_preview import QueuePreviewPanel


def test_draft_contains_company_and_date_and_is_deterministic():
    draft = build_followup_draft("Acme A.Ş.", datetime(2026, 3, 5, 10, 0))
    assert draft == build_followup_draft("Acme A.Ş.", datetime(2026, 3, 5, 23, 59))
    assert "Acme A.Ş." in draft
    assert "05.03.2026" in draft
    assert draft.startswith("Konu: Başvurum hakkında takip - Acme A.Ş.")


def test_draft_without_date_or_name_has_fallbacks():
    draft = build_followup_draft("", None)
    assert "şirketiniz" in draft
    assert "daha önce" in draft


def test_copy_button_puts_draft_on_clipboard(qtbot):
    panel = QueuePreviewPanel()
    qtbot.addWidget(panel)
    assert not panel._followup_button.isEnabled()
    row = ApplicationRow(
        id=1, company_id=1, company_name="Acme", domain="acme.com", email="ik@acme.com",
        email_is_role=True, mx_valid=True, status="sent", tailored=False, matched_tags=(),
        cv_pdf_path=None, mail_subject="s", mail_body="b", created_at=datetime(2026, 1, 1),
        sent_at=datetime(2026, 2, 1), error=None,
    )
    panel.show_row(row, identity_email="ben@x.com", test_mode=True)
    QApplication.clipboard().clear()
    panel._followup_button.click()
    text = QApplication.clipboard().text()
    assert "Acme" in text and "01.02.2026" in text
