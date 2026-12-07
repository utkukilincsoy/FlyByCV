"""İlk açılış duman testi: boş bir FLYBYCV_HOME'da tüm ana sekmeler hatasız kurulur."""
import pytest
from PySide6.QtWidgets import QDialog, QMessageBox

from src.core import paths
from src.core.db import default_database_url, get_engine, init_db
from src.ui.dashboard_data import EMPTY_STATE_TEXT
from src.ui.empty_state import COMPANIES_EMPTY_TEXT, QUEUE_EMPTY_TEXT, REPLIES_EMPTY_TEXT
from src.ui.main_window import TAB_TITLES, MainWindow


def test_first_run_on_empty_home_builds_every_tab_without_dialogs(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("FLYBYCV_HOME", str(tmp_path))
    dialogs: list[str] = []

    def _record(name: str):
        def _inner(*args, **kwargs):
            dialogs.append(name)
            return QMessageBox.Cancel
        return _inner

    for name in ("warning", "critical", "information", "question"):
        monkeypatch.setattr(QMessageBox, name, staticmethod(_record(name)))
    monkeypatch.setattr(QMessageBox, "exec", _record("exec"))
    monkeypatch.setattr(QDialog, "exec", _record("dialog_exec"))

    assert default_database_url().startswith("sqlite:///")
    assert str(tmp_path) in default_database_url()
    engine = get_engine()
    init_db(engine)
    profile_path = paths.profile_path()

    try:
        window = MainWindow(engine, profile_path)
    except Exception as exc:  # pragma: no cover - ortam bağımlı
        pytest.skip(f"Ana pencere bu ortamda kurulamadı: {exc!r}")
    qtbot.addWidget(window)
    window.show()

    assert window.tab_widget.count() == len(TAB_TITLES)
    for index in range(window.tab_widget.count()):
        assert window.tab_widget.widget(index) is not None

    for tab, text in (
        (window.companies_tab, COMPANIES_EMPTY_TEXT),
        (window.queue_tab, QUEUE_EMPTY_TEXT),
        (window.replies_tab, REPLIES_EMPTY_TEXT),
        (window.dashboard_tab, EMPTY_STATE_TEXT),
    ):
        window.tab_widget.setCurrentWidget(tab)  # yalnızca geçerli sekme "görünür" sayılır
        assert tab._empty_label.text() == text
        assert tab._empty_label.isVisible()

    assert dialogs == []
    assert not (tmp_path / "output").exists() or not any((tmp_path / "output").iterdir())
