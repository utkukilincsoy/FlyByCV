"""Onay Kuyruğu sekmesi için sağdaki önizleme paneli: alıcı, konu, gövde, etiket, CV PDF'i.

Veritabanına dokunmaz -- tüm metinler `src/ui/queue_data.py`'nin saf fonksiyonlarından gelir;
`show_row()`'a geçilen değerler çağıranın (`queue_tab.py`) açtığı kısa oturumdan üretilir.
"""
import logging
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.core.models import STATUS_SENDING
from src.ui.followup_template import build_followup_draft
from src.ui.icons import set_icon
from src.ui.stage_data import STAGE_CHOICES
from src.ui.queue_data import (
    PERSON_ADDRESS_WARNING_TEXT,
    SENDING_WARNING_TEXT,
    ApplicationRow,
    format_recipient_line,
    format_tags_line,
    is_person_address,
)

logger = logging.getLogger(__name__)

# QtPdf, PySide6-Essentials paketlemesinde (PyInstaller) düşebilir; o durumda gömülü önizleme
# yerine "PDF'i aç" butonuyla varsayılan programda açmaya düşülür.
try:
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtPdfWidgets import QPdfView

    PDF_VIEW_AVAILABLE = True
except ImportError:  # pragma: no cover - bu venv'de QtPdf mevcut, sadece paketleme yedeği
    PDF_VIEW_AVAILABLE = False

RECIPIENT_TEST_STYLE = "background-color: #F9C846; color: #000000; padding: 6px; font-weight: bold;"
RECIPIENT_REAL_STYLE = "background-color: #C62828; color: #FFFFFF; padding: 6px; font-weight: bold;"
SENDING_WARNING_STYLE = "background-color: #F9C846; color: #000000; padding: 6px; font-weight: bold;"

PDF_UNAVAILABLE_TEXT = (
    "Bu kurulumda gömülü PDF önizlemesi yok; \"PDF'i aç\" ile varsayılan programda açabilirsiniz."
)
PDF_MISSING_TEXT = "CV PDF'i bulunamadı (dosya diskte yok)."
NO_SELECTION_TEXT = "Önizlemek için tablodan bir satır seçin."


class QueuePreviewPanel(QWidget):
    """Seçili başvurunun alıcı/konu/gövde/etiket/PDF önizlemesini gösterir.

    Altta küçük bir not + aşama düzenleyicisi vardır; kaydetmek yalnızca `note_stage_save_requested`
    sinyalini yayar (panel veritabanına dokunmaz). Durum/onay/gönderimle ilgisi yoktur.
    """

    note_stage_save_requested = Signal(int, str, object)  # başvuru id, not, aşama (str | None)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._current_application_id: Optional[int] = None

        self._note_edit = QPlainTextEdit(self)
        self._note_edit.setPlaceholderText("Kendi notunuz (yalnızca size görünür, mail'e girmez)")
        self._note_edit.setMaximumHeight(60)
        self._stage_combo = QComboBox(self)
        for label, value in STAGE_CHOICES:
            self._stage_combo.addItem(label, value)
        self._save_note_button = QPushButton("Notu kaydet", self)
        self._save_note_button.clicked.connect(self._on_save_note_stage)

        self._followup_button = QPushButton("Takip taslağını kopyala", self)
        set_icon(self._followup_button, "copy")
        self._followup_button.setToolTip("Sabit Türkçe takip taslağını panoya kopyalar (göndermez).")
        self._followup_button.clicked.connect(self._on_copy_followup)
        self._followup_draft = ""

        self._sending_warning_label = QLabel(self)
        self._sending_warning_label.setWordWrap(True)
        self._sending_warning_label.setStyleSheet(SENDING_WARNING_STYLE)

        self._person_warning_label = QLabel(PERSON_ADDRESS_WARNING_TEXT, self)
        self._person_warning_label.setWordWrap(True)
        self._person_warning_label.setStyleSheet(SENDING_WARNING_STYLE)

        self._recipient_label = QLabel(self)
        self._recipient_label.setWordWrap(True)

        self._subject_label = QLabel(self)
        self._subject_label.setWordWrap(True)

        self._body_view = QPlainTextEdit(self)
        self._body_view.setReadOnly(True)

        self._tags_label = QLabel(self)
        self._tags_label.setWordWrap(True)

        self._open_pdf_button = QPushButton("PDF'i aç", self)
        self._open_pdf_button.clicked.connect(self._on_open_pdf)
        self._open_pdf_button.setEnabled(False)

        self._pdf_status_label = QLabel(self)
        self._pdf_status_label.setWordWrap(True)

        self._pdf_document: Optional["QPdfDocument"] = None
        self._pdf_view: Optional["QPdfView"] = None
        if PDF_VIEW_AVAILABLE:
            self._pdf_document = QPdfDocument(self)
            self._pdf_view = QPdfView(self)
            self._pdf_view.setDocument(self._pdf_document)
            self._pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
            self._pdf_view.setPageMode(QPdfView.PageMode.MultiPage)

        pdf_row = QHBoxLayout()
        pdf_row.addWidget(QLabel("CV PDF:", self))
        pdf_row.addWidget(self._open_pdf_button)
        pdf_row.addStretch(1)

        layout = QVBoxLayout(self)
        layout.addWidget(self._sending_warning_label)
        layout.addWidget(self._person_warning_label)
        layout.addWidget(self._recipient_label)
        layout.addWidget(QLabel("Konu:", self))
        layout.addWidget(self._subject_label)
        layout.addWidget(QLabel("Mail gövdesi:", self))
        layout.addWidget(self._body_view, 1)
        layout.addWidget(QLabel("Eşleşen etiketler:", self))
        layout.addWidget(self._tags_label)
        layout.addWidget(QLabel("Not ve aşama (takip için):", self))
        layout.addWidget(self._note_edit)
        stage_row = QHBoxLayout()
        stage_row.addWidget(QLabel("Aşama:", self))
        stage_row.addWidget(self._stage_combo)
        stage_row.addWidget(self._save_note_button)
        stage_row.addStretch(1)
        layout.addLayout(stage_row)
        layout.addLayout(pdf_row)
        layout.addWidget(self._followup_button, 0)
        layout.addWidget(self._pdf_status_label)
        if self._pdf_view is not None:
            layout.addWidget(self._pdf_view, 2)

        self._current_pdf_path: Optional[Path] = None
        self.clear()

    def clear(self) -> None:
        """Seçim yokken (veya seçim kaldırıldığında) gösterilecek boş durum."""
        self._sending_warning_label.hide()
        self._person_warning_label.hide()
        self._recipient_label.setText(NO_SELECTION_TEXT)
        self._recipient_label.setStyleSheet("")
        self._subject_label.setText("—")
        self._body_view.setPlainText("")
        self._tags_label.setText("—")
        self._open_pdf_button.setEnabled(False)
        self._pdf_status_label.setText("")
        self._current_pdf_path = None
        self._current_application_id = None
        self._note_edit.setPlainText("")
        self._note_edit.setEnabled(False)
        self._stage_combo.setCurrentIndex(0)
        self._stage_combo.setEnabled(False)
        self._save_note_button.setEnabled(False)
        self._followup_button.setEnabled(False)
        self._followup_draft = ""
        if self._pdf_document is not None:
            self._pdf_document.close()

    def _on_save_note_stage(self) -> None:
        if self._current_application_id is None:
            return
        self.note_stage_save_requested.emit(
            self._current_application_id,
            self._note_edit.toPlainText(),
            self._stage_combo.currentData(),
        )

    def _on_copy_followup(self) -> None:
        """Yalnızca panoya yazar; gönderim/DB yok."""
        if self._followup_draft:
            QApplication.clipboard().setText(self._followup_draft)

    def show_row(self, row: ApplicationRow, *, identity_email: str, test_mode: bool) -> None:
        """Verilen satırın önizlemesini gösterir."""
        if row.status == STATUS_SENDING:
            self._sending_warning_label.setText(SENDING_WARNING_TEXT)
            self._sending_warning_label.show()
        else:
            self._sending_warning_label.hide()
        self._person_warning_label.setVisible(is_person_address(row))

        self._recipient_label.setText(
            format_recipient_line(row, identity_email=identity_email, test_mode=test_mode)
        )
        self._recipient_label.setStyleSheet(RECIPIENT_TEST_STYLE if test_mode else RECIPIENT_REAL_STYLE)

        self._subject_label.setText(row.mail_subject or "—")
        self._body_view.setPlainText(row.mail_body or "")
        self._tags_label.setText(format_tags_line(row))

        self._current_application_id = row.id
        self._followup_draft = build_followup_draft(row.company_name, row.sent_at)
        self._followup_button.setEnabled(True)
        self._note_edit.setEnabled(True)
        self._stage_combo.setEnabled(True)
        self._save_note_button.setEnabled(True)
        self._note_edit.setPlainText(row.note or "")
        stage_index = self._stage_combo.findData(row.stage)
        self._stage_combo.setCurrentIndex(max(stage_index, 0))

        self._current_pdf_path = Path(row.cv_pdf_path) if row.cv_pdf_path else None
        self._load_pdf()

    def _load_pdf(self) -> None:
        path = self._current_pdf_path
        if path is None or not path.exists():
            self._open_pdf_button.setEnabled(False)
            self._pdf_status_label.setText(PDF_MISSING_TEXT)
            if self._pdf_document is not None:
                self._pdf_document.close()
            return

        self._open_pdf_button.setEnabled(True)
        if self._pdf_document is None:
            self._pdf_status_label.setText(PDF_UNAVAILABLE_TEXT)
            return

        self._pdf_status_label.setText("")
        self._pdf_document.load(str(path))

    def _on_open_pdf(self) -> None:
        if self._current_pdf_path is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._current_pdf_path)))
