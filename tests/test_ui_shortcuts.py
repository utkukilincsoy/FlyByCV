"""Ana pencere klavye kısayolları: gezinme (Ctrl+1..7), arama (Ctrl+F), yenileme (F5)."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication

from src.ui.main_window import TAB_TITLES, MainWindow, tab_tooltip


def _window(qtbot, engine, tmp_path):
    window = MainWindow(engine, tmp_path / "master_profile.json")
    qtbot.addWidget(window)
    window.show()
    window.activateWindow()
    QApplication.setActiveWindow(window)
    return window


def test_ctrl_number_switches_tabs(qtbot, engine, tmp_path):
    window = _window(qtbot, engine, tmp_path)
    for index in range(len(TAB_TITLES)):
        qtbot.keyClick(window, getattr(Qt, f"Key_{index + 1}"), Qt.ControlModifier)
        assert window.tab_widget.currentIndex() == index


def test_ctrl_f_focuses_search_box(qtbot, engine, tmp_path):
    window = _window(qtbot, engine, tmp_path)
    window.tab_widget.setCurrentIndex(TAB_TITLES.index("Şirketler"))
    qtbot.keyClick(window, Qt.Key_F, Qt.ControlModifier)
    assert window.companies_tab._search_box.hasFocus()

    window.tab_widget.setCurrentIndex(TAB_TITLES.index("Onay Kuyruğu"))
    qtbot.keyClick(window, Qt.Key_F, Qt.ControlModifier)
    assert window.queue_tab._search_edit.hasFocus()


def test_f5_refreshes_current_tab_only_for_refreshable_tabs(qtbot, engine, tmp_path, monkeypatch):
    window = _window(qtbot, engine, tmp_path)
    calls = []
    monkeypatch.setattr(window.companies_tab, "reload", lambda: calls.append("companies"))
    monkeypatch.setattr(window.settings_tab, "reload", lambda: calls.append("settings"))

    window.tab_widget.setCurrentIndex(TAB_TITLES.index("Şirketler"))
    qtbot.keyClick(window, Qt.Key_F5)
    assert calls == ["companies"]

    window.tab_widget.setCurrentIndex(TAB_TITLES.index("Ayarlar"))
    calls.clear()  # Ayarlar'a geçişin kendi reload'u sayılmaz
    qtbot.keyClick(window, Qt.Key_F5)
    assert calls == []


def test_no_shortcut_for_send_approve_or_emergency_stop(qtbot, engine, tmp_path):
    window = _window(qtbot, engine, tmp_path)
    keys = {s.key().toString() for s in window._shortcuts}
    expected = {f"Ctrl+{i}" for i in range(1, 8)} | {"Ctrl+F", "F5"}
    assert keys == expected
    for button in (window.queue_tab._send_button, window.queue_tab._approve_button, window.status_strip._stop_button):
        assert button.shortcut() == QKeySequence()


def test_tab_tooltips_show_turkish_shortcut_hints(qtbot, engine, tmp_path):
    window = _window(qtbot, engine, tmp_path)
    assert window.tab_widget.tabToolTip(0) == "Otopilot (Ctrl+1) · F5: yenile"
    assert "Ctrl+F: ara" in window.tab_widget.tabToolTip(1)
    assert window.tab_widget.tabToolTip(5) == "Ayarlar (Ctrl+6)"
    assert tab_tooltip(6).startswith("Özet (Ctrl+7)")


def test_dashboard_today_card_navigates_to_queue_and_replies(qtbot, engine, tmp_path):
    window = _window(qtbot, engine, tmp_path)
    window.dashboard_tab.queue_requested.emit("followup")
    assert window.tab_widget.currentIndex() == TAB_TITLES.index("Onay Kuyruğu")
    assert window.queue_tab._filter_box.currentData() == "followup"

    window.dashboard_tab.replies_requested.emit("pending")
    assert window.tab_widget.currentIndex() == TAB_TITLES.index("Cevaplar")
    assert window.replies_tab._filter_box.currentData() == "pending"
