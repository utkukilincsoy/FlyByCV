"""Dashboard sekmesi: şirket/başvuru durumu/gelen cevap sayılarının özeti.

Salt okuma bir sekme -- açılışta ve "Yenile"ye basınca kendi kısa ömürlü oturumuyla
(`src/ui/dashboard_data.py::load_dashboard_stats`) veritabanını okur, hiçbir şeye yazmaz. Ağa
çıkmadığı için (kural 8 kapsamı dışı) arka plan işçisi gerekmiyor -- diğer sekmelerin
`JobWorker`'ından farklı olarak.
"""
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from sqlalchemy.engine import Engine

from src.core.db import get_session
from src.ui.icons import set_icon
from src.ui.empty_state_widget import EmptyStateWidget
from src.ui.export_data import EXPORT_PERSONAL_DATA_WARNING, default_export_path, write_history_csv
from src.ui.dashboard_data import (
    EMPTY_STATE_TEXT,
    format_company_lines,
    format_funnel_lines,
    format_reply_lines,
    format_status_lines,
    load_dashboard_stats,
    load_funnel_stats,
)


def _section(title: str, parent: QWidget) -> tuple[QGroupBox, QLabel]:
    box = QGroupBox(title, parent)
    label = QLabel(box)
    label.setWordWrap(True)
    layout = QVBoxLayout(box)
    layout.addWidget(label)
    return box, label


class DashboardTab(QWidget):
    """Dashboard sekmesi: üst tarafta "Yenile", altında üç kutu ya da boş durum mesajı."""

    def __init__(self, engine: Engine, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._engine = engine

        self._refresh_button = QPushButton("Yenile", self)
        self._refresh_button.setProperty("class", "flat")
        set_icon(self._refresh_button, "refresh")
        self._refresh_button.clicked.connect(self.reload)

        self._export_button = QPushButton("Dışa aktar (CSV)", self)
        set_icon(self._export_button, "export")
        self._export_button.clicked.connect(self.export_csv)

        self._empty_label = EmptyStateWidget("Henüz veri yok", EMPTY_STATE_TEXT, "tab_dashboard", parent=self)

        self._companies_box, self._companies_label = _section("Şirketler", self)
        self._status_box, self._status_label = _section("Başvuru durumu", self)
        self._reply_box, self._reply_label = _section("Gelen cevaplar", self)
        self._funnel_box, self._funnel_label = _section("Başvuru hunisi", self)

        layout = QVBoxLayout(self)
        layout.addWidget(self._refresh_button)
        layout.addWidget(self._export_button)
        layout.addWidget(self._empty_label)
        layout.addWidget(self._companies_box)
        layout.addWidget(self._status_box)
        layout.addWidget(self._reply_box)
        layout.addWidget(self._funnel_box)
        layout.addStretch(1)

        self.reload()

    def reload(self) -> None:
        """İstatistikleri veritabanından yeniden okur (kısa ömürlü oturum)."""
        with get_session(self._engine) as session:
            stats = load_dashboard_stats(session)
            funnel = load_funnel_stats(session)

        self._empty_label.setVisible(not stats.has_data)
        for box in (self._companies_box, self._status_box, self._reply_box, self._funnel_box):
            box.setVisible(stats.has_data)
        if not stats.has_data:
            return

        self._companies_label.setText("\n".join(format_company_lines(stats)))
        self._status_label.setText("\n".join(format_status_lines(stats)))
        self._reply_label.setText("\n".join(format_reply_lines(stats)))
        self._funnel_label.setText("\n".join(format_funnel_lines(funnel)))

    def export_csv(self) -> None:
        """Başvuru geçmişini kullanıcının seçtiği dosyaya CSV olarak yazar (salt okunur)."""
        QMessageBox.warning(self, "Kişisel veri uyarısı", EXPORT_PERSONAL_DATA_WARNING)
        filename, _ = QFileDialog.getSaveFileName(
            self, "Başvuru geçmişini dışa aktar", str(default_export_path()), "CSV (*.csv)"
        )
        if not filename:
            return
        try:
            with get_session(self._engine) as session:
                count = write_history_csv(session, Path(filename))
        except OSError as exc:
            QMessageBox.critical(self, "Dışa aktar", f"Dosya yazılamadı: {exc}")
            return
        QMessageBox.information(self, "Dışa aktar", f"{count} başvuru dışa aktarıldı.")
