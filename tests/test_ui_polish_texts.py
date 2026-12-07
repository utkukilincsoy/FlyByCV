"""Türkçe metin cilası: MX başlığı ve SMTP/IMAP ipuçları."""
from PySide6.QtCore import Qt

from src.ui import company_data, queue_data
from src.ui.companies_model import CompanyTableModel
from src.ui.queue_model import QueueTableModel
from src.ui.settings_data import FIELD_HINTS_TR


def test_mx_column_renamed_and_has_header_tooltip():
    assert "MX" not in company_data.COLUMN_TITLES
    assert "MX" not in queue_data.COLUMN_TITLES
    assert "Mail alıyor mu?" in company_data.COLUMN_TITLES
    for model, titles in ((CompanyTableModel(), company_data.COLUMN_TITLES),
                          (QueueTableModel(), queue_data.COLUMN_TITLES)):
        section = titles.index("Mail alıyor mu?")
        tip = model.headerData(section, Qt.Horizontal, Qt.ToolTipRole)
        assert tip and "e-posta alabiliyor" in tip


def test_custom_mail_fields_have_hints():
    for key in ("custom_smtp_host", "custom_smtp_port", "custom_smtp_security",
                "custom_imap_host", "custom_imap_port"):
        assert FIELD_HINTS_TR[key]
