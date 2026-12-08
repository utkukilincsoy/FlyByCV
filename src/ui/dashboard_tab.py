"""Dashboard sekmesi: şirket/başvuru durumu/gelen cevap sayılarının özeti.

Salt okuma bir sekme -- açılışta ve "Yenile"ye basınca kendi kısa ömürlü oturumuyla
(`src/ui/dashboard_data.py::load_dashboard_stats`) veritabanını okur, hiçbir şeye yazmaz. Ağa
çıkmadığı için (kural 8 kapsamı dışı) arka plan işçisi gerekmiyor -- diğer sekmelerin
`JobWorker`'ından farklı olarak.
"""
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from sqlalchemy.engine import Engine

from src.core.db import get_session
from src.core.logging_setup import log_path
from src.cv_builder.ats_check import ats_issues, format_ats_lines
from src.cv_builder.profile_loader import load_profile
from src.core.paths import logs_dir, profile_path
from src.core.settings import KEY_TEST_MODE, get_setting
from src.core.timeutil import now_istanbul
from src.core.models import REPLY_PENDING, STATUS_QUEUED
from src.ui.icons import set_icon
from src.ui.empty_state_widget import EmptyStateWidget
from src.ui.daily_report import (
    build_daily_report,
    build_weekly_report,
    format_daily_report_lines,
    format_weekly_report_lines,
)
from src.ui.problems_data import format_problem_lines, read_recent_problems
from src.ui.streak_data import build_streak, format_streak_lines
from src.ui.insights_data import format_insight_lines, rates_by_city, rates_by_source
from src.ui.queue_data import FILTER_FOLLOWUP
from src.ui.export_data import EXPORT_PERSONAL_DATA_WARNING, default_export_path, write_history_csv
from src.ui.dashboard_data import (
    EMPTY_STATE_TEXT,
    format_company_lines,
    format_funnel_lines,
    format_reply_lines,
    format_status_lines,
    load_dashboard_stats,
    NOTHING_TODO_TEXT,
    format_stage_lines,
    format_today_lines,
    load_today_todo,
    load_funnel_stats,
    load_stage_counts,
)


def _ats_lines() -> list[str]:
    """Profil okunup ATS kontrolünden geçirilir; okunamazsa nedeni söyler (çökmez)."""
    try:
        profile = load_profile(profile_path())
    except FileNotFoundError:
        return ["Profil dosyası yok. Kişisel bilgiler sayfasından oluşturabilirsin."]
    except Exception:  # bozuk profil: kontrol edilemez, uygulama açılışı etkilenmez
        return ["Profil okunamadı; Profil sekmesinden düzeltebilirsin."]
    return format_ats_lines(ats_issues(profile))


def _section(title: str, parent: QWidget) -> tuple[QFrame, QLabel]:
    """Kart görünümlü bölüm: başlık + metin satırları."""
    box = QFrame(parent)
    box.setProperty("class", "card")
    title_label = QLabel(title, box)
    title_label.setStyleSheet("font-weight: bold;")
    label = QLabel(box)
    label.setWordWrap(True)
    layout = QVBoxLayout(box)
    layout.setSpacing(8)
    layout.addWidget(title_label)
    layout.addWidget(label)
    layout.addStretch(1)
    return box, label


def _tile(title: str, parent: QWidget) -> tuple[QFrame, QLabel]:
    """Büyük sayılı kart (üstte küçük gri başlık)."""
    box = QFrame(parent)
    box.setProperty("class", "card")
    title_label = QLabel(title, box)
    title_label.setProperty("class", "secondary")
    value = QLabel("0", box)
    value.setStyleSheet("font-size: 24px; font-weight: bold;")
    layout = QVBoxLayout(box)
    layout.setSpacing(4)
    layout.addWidget(title_label)
    layout.addWidget(value)
    return box, value


class DashboardTab(QWidget):
    """Dashboard sekmesi: üst tarafta "Yenile", altında üç kutu ya da boş durum mesajı."""

    #: "Bugün ne yapmalıyım?" düğmeleri: yalnızca gezinme (MainWindow sekmeyi/süzgeci açar).
    queue_requested = Signal(str)  # Onay Kuyruğu durum süzgeci değeri
    replies_requested = Signal(str)  # Cevaplar kategori süzgeci değeri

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
        self._stage_box, self._stage_label = _section("Aşama dağılımı", self)
        self._report_box, self._report_label = _section("Gün raporu (bugün)", self)
        self._report_copy_button = QPushButton("Raporu panoya kopyala", self._report_box)
        self._report_copy_button.setProperty("class", "flat")
        set_icon(self._report_copy_button, "copy")
        self._report_copy_button.clicked.connect(self._copy_report)
        self._report_box.layout().addWidget(self._report_copy_button)
        self._report_save_button = QPushButton("Raporu dosyaya kaydet", self._report_box)
        self._report_save_button.setProperty("class", "flat")
        set_icon(self._report_save_button, "export")
        self._report_save_button.clicked.connect(self._save_report)
        self._report_box.layout().addWidget(self._report_save_button)
        self._report_text = ""
        self._problems_box, self._problems_label = _section("Son sorunlar", self)
        self._weekly_box, self._weekly_label = _section("Son 7 gün", self)
        self._ats_box, self._ats_label = _section("ATS hazırlığı", self)
        self._streak_box, self._streak_label = _section("Seri ve rozetler", self)
        self._insight_box, self._insight_label = _section("Neyin işe yaradığı", self)
        self._problems_open_button = QPushButton("Günlük klasörünü aç", self._problems_box)
        self._problems_open_button.setProperty("class", "flat")
        set_icon(self._problems_open_button, "export")
        self._problems_open_button.clicked.connect(self._open_logs_folder)
        self._problems_box.layout().addWidget(self._problems_open_button)

        self._today_box = QFrame(self)
        self._today_box.setProperty("class", "card")
        today_title = QLabel("Bugün ne yapmalıyım?", self._today_box)
        today_title.setStyleSheet("font-size: 15px; font-weight: bold;")
        self._today_label = QLabel(self._today_box)
        self._today_label.setWordWrap(True)
        self._today_queue_button = QPushButton("Onay bekleyenlere git", self._today_box)
        self._today_followup_button = QPushButton("Takip edilecekleri göster", self._today_box)
        self._today_replies_button = QPushButton("Cevaplara git", self._today_box)
        set_icon(self._today_queue_button, "send")
        set_icon(self._today_followup_button, "followup")
        set_icon(self._today_replies_button, "tab_replies")
        self._today_queue_button.clicked.connect(lambda: self.queue_requested.emit(STATUS_QUEUED))
        self._today_followup_button.clicked.connect(lambda: self.queue_requested.emit(FILTER_FOLLOWUP))
        self._today_replies_button.clicked.connect(lambda: self.replies_requested.emit(REPLY_PENDING))
        today_layout = QVBoxLayout(self._today_box)
        today_layout.setSpacing(8)
        today_layout.addWidget(today_title)
        today_layout.addWidget(self._today_label)
        today_buttons = QHBoxLayout()
        for button in (self._today_queue_button, self._today_followup_button, self._today_replies_button):
            today_buttons.addWidget(button)
        today_buttons.addStretch(1)
        today_layout.addLayout(today_buttons)

        self._tile_boxes: list[QFrame] = []
        self._tile_values: dict[str, QLabel] = {}
        tile_row = QHBoxLayout()
        for key, title in (
            ("companies", "Şirket"),
            ("sent", "Gönderilen"),
            ("replied", "Cevap gelen"),
            ("queued", "Onay bekleyen"),
        ):
            box, value = _tile(title, self)
            self._tile_boxes.append(box)
            self._tile_values[key] = value
            tile_row.addWidget(box)

        layout = QVBoxLayout(self)
        button_row = QHBoxLayout()
        button_row.addWidget(self._export_button)
        button_row.addWidget(self._refresh_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)
        layout.addWidget(self._empty_label)
        layout.addWidget(self._today_box)
        layout.addLayout(tile_row)
        grid = QGridLayout()
        grid.setSpacing(8)
        for index, box in enumerate(
            (
                self._companies_box, self._status_box, self._reply_box, self._funnel_box, self._stage_box,
                self._report_box, self._weekly_box, self._streak_box, self._insight_box,
                self._ats_box, self._problems_box,
            )
        ):
            grid.addWidget(box, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addStretch(1)

        self.reload()

    def reload(self) -> None:
        """İstatistikleri veritabanından yeniden okur (kısa ömürlü oturum)."""
        with get_session(self._engine) as session:
            stats = load_dashboard_stats(session)
            funnel = load_funnel_stats(session)
            stage_counts = load_stage_counts(session)
            todo = load_today_todo(session)
            test_mode = bool(get_setting(session, KEY_TEST_MODE))
            report = build_daily_report(session, now_istanbul().date())
            weekly = build_weekly_report(session, now_istanbul().date())
            streak = build_streak(session, now_istanbul().date())
            city_rates = rates_by_city(session)
            source_rates = rates_by_source(session)

        self._empty_label.setVisible(not stats.has_data)
        # Gün raporu her zaman görünür: sıfır sayımlar da bilgi verir.
        self._report_box.setVisible(True)
        self._problems_box.setVisible(True)
        self._weekly_box.setVisible(True)
        self._ats_box.setVisible(True)
        self._streak_box.setVisible(True)
        self._insight_box.setVisible(True)
        self._insight_label.setText("\n".join(
            format_insight_lines("Şehre göre", city_rates) + format_insight_lines("Kaynağa göre", source_rates)
        ))
        self._streak_label.setText("\n".join(format_streak_lines(streak)))
        self._weekly_label.setText("\n".join(format_weekly_report_lines(weekly, test_mode=test_mode)))
        self._ats_label.setText("\n".join(_ats_lines()))
        self._problems_label.setText("\n".join(format_problem_lines(read_recent_problems(log_path()))))
        self._report_text = "\n".join(format_daily_report_lines(report, test_mode=test_mode))
        self._report_label.setText(self._report_text)
        for box in (
            self._companies_box, self._status_box, self._reply_box, self._funnel_box, self._stage_box,
            self._today_box, *self._tile_boxes,
        ):
            box.setVisible(stats.has_data)
        if not stats.has_data:
            return

        self._companies_label.setText("\n".join(format_company_lines(stats)))
        self._status_label.setText("\n".join(format_status_lines(stats)))
        self._reply_label.setText("\n".join(format_reply_lines(stats)))
        self._funnel_label.setText("\n".join(format_funnel_lines(funnel)))
        self._today_label.setText("\n".join(format_today_lines(todo)) if todo.total else NOTHING_TODO_TEXT)
        self._today_queue_button.setEnabled(todo.queued_for_approval > 0)
        self._today_followup_button.setEnabled(todo.followups_due > 0)
        self._today_replies_button.setEnabled(todo.unclassified_replies > 0)
        self._stage_label.setText("\n".join(format_stage_lines(stage_counts)))
        self._tile_values["companies"].setText(str(stats.total_companies))
        self._tile_values["sent"].setText(str(funnel.sent))
        self._tile_values["replied"].setText(str(funnel.replied))
        self._tile_values["queued"].setText(str(stats.status_counts.get(STATUS_QUEUED, 0)))

    def _open_logs_folder(self) -> None:
        """Günlük klasörünü dosya yöneticisinde açar (yalnızca gösterir, değiştirmez)."""
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(logs_dir())))

    def _save_report(self) -> None:
        """Gün raporunu kullanıcının seçtiği düz metin dosyasına yazar (Belgeler varsayılan)."""
        stamp = now_istanbul().strftime("%Y%m%d")
        default = default_export_path().with_name(f"flybycv_gun_raporu_{stamp}.txt")
        filename, _ = QFileDialog.getSaveFileName(self, "Gün raporunu kaydet", str(default), "Metin (*.txt)")
        if not filename:
            return
        Path(filename).write_text(self._report_text + "\n", encoding="utf-8")

    def _copy_report(self) -> None:
        """Gün raporunu panoya kopyalar (yalnızca pano; gönderim ya da kayıt yok)."""
        QApplication.clipboard().setText(self._report_text)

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
