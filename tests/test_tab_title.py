from src.core.db import get_session
from src.ui.main_window import TAB_TITLES, MainWindow
from src.ui.tab_title import format_tab_title
from tests.conftest import build_company


def test_format_tab_title() -> None:
    assert format_tab_title("Onay Kuyruğu", 5) == "Onay Kuyruğu (5)"
    assert format_tab_title("Cevaplar", 0) == "Cevaplar"


def test_dashboard_renamed_order_unchanged() -> None:
    assert TAB_TITLES[6] == "Özet"
    assert TAB_TITLES[:3] == ("Otopilot", "Şirketler", "Onay Kuyruğu")


def test_window_shows_company_count(qtbot, engine, tmp_path) -> None:
    with get_session(engine) as session:
        session.add(build_company())
        session.commit()
    window = MainWindow(engine, tmp_path / "master_profile.json")
    qtbot.addWidget(window)
    assert window.tab_widget.tabText(1) == "Şirketler (1)"
    assert window.tab_widget.tabText(6) == "Özet"
