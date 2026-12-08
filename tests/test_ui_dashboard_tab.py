"""src/ui/dashboard_tab.py için küçük bir duman (smoke) testi (qtbot)."""
from PySide6.QtCore import Qt

from src.core.db import get_session
from src.core.models import STATUS_SENT
from src.ui.dashboard_data import EMPTY_STATE_TEXT
from src.ui.dashboard_tab import DashboardTab
from tests.conftest import build_application_row


def _make_tab(qtbot, engine) -> DashboardTab:
    tab = DashboardTab(engine)
    qtbot.addWidget(tab)
    tab.show()  # isVisible() denetimleri için -- widget hiç gösterilmeden hep False döner
    return tab


def test_dashboard_tab_shows_empty_state_message_when_no_data(qtbot, engine):
    tab = _make_tab(qtbot, engine)

    assert tab._empty_label.isVisible()
    assert tab._empty_label.text() == EMPTY_STATE_TEXT
    assert not tab._companies_box.isVisible()


def test_dashboard_tab_shows_stats_after_reload(qtbot, engine, pdf_path):
    with get_session(engine) as session:
        build_application_row(session, domain="acme.com", cv_pdf_path=pdf_path, status=STATUS_SENT)
        session.commit()

    tab = _make_tab(qtbot, engine)

    assert not tab._empty_label.isVisible()
    assert tab._companies_box.isVisible()
    assert "Toplam şirket: 1" in tab._companies_label.text()
    assert "gönderildi: 1" in tab._status_label.text()


def test_dashboard_tab_reload_button_refreshes_stats(qtbot, engine, pdf_path):
    tab = _make_tab(qtbot, engine)
    assert tab._empty_label.isVisible()

    with get_session(engine) as session:
        build_application_row(session, domain="acme.com", cv_pdf_path=pdf_path)
        session.commit()

    qtbot.mouseClick(tab._refresh_button, Qt.LeftButton)

    assert not tab._empty_label.isVisible()


def test_dashboard_export_button_exists(qtbot, engine):
    tab = _make_tab(qtbot, engine)
    assert tab._export_button.text() == "Dışa aktar (CSV)"


def test_dashboard_tab_shows_stage_distribution_and_tiles(qtbot, engine, pdf_path):
    with get_session(engine) as session:
        build_application_row(session, domain="acme.com", cv_pdf_path=pdf_path, stage="offer")
        session.commit()

    tab = _make_tab(qtbot, engine)

    assert tab._stage_box.isVisible()
    assert "Teklif: 1" in tab._stage_label.text()
    assert tab._tile_values["companies"].text() == "1"
    assert tab._refresh_button.property("class") == "flat"


def test_today_card_buttons_emit_navigation_signals(qtbot, engine, pdf_path):
    from src.core.models import REPLY_PENDING

    with get_session(engine) as session:
        build_application_row(session, domain="acme.com", cv_pdf_path=pdf_path)
        session.commit()
    tab = _make_tab(qtbot, engine)

    assert "Onay bekleyen başvuru: 1" in tab._today_label.text()
    assert tab._today_queue_button.isEnabled()
    assert not tab._today_followup_button.isEnabled()
    assert not tab._today_replies_button.isEnabled()
    with qtbot.waitSignal(tab.queue_requested) as blocker:
        tab._today_queue_button.click()
    assert blocker.args == ["queued"]
    assert REPLY_PENDING == "pending"


def test_daily_report_card_copies_todays_report_to_clipboard(qtbot, engine, pdf_path):
    from PySide6.QtWidgets import QApplication

    from src.core.models import STATUS_SENT, utcnow

    with get_session(engine) as session:
        build_application_row(
            session, domain="rapor.com", cv_pdf_path=pdf_path, status=STATUS_SENT, sent_at=utcnow()
        )
    tab = _make_tab(qtbot, engine)

    assert tab._report_box.isVisible()
    assert tab._report_label.text().startswith("Gün raporu — ")
    tab._report_copy_button.click()
    assert QApplication.clipboard().text() == tab._report_label.text()


def test_problems_card_is_visible_and_shows_empty_message_without_log(qtbot, engine):
    tab = _make_tab(qtbot, engine)

    assert tab._problems_box.isVisible()
    assert tab._problems_label.text()  # boş olsa bile bir metin var


def test_daily_report_can_be_saved_to_a_chosen_text_file(qtbot, engine, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    target = tmp_path / "rapor.txt"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(target), "Metin (*.txt)"))
    tab = _make_tab(qtbot, engine)

    tab._report_save_button.click()

    assert target.read_text(encoding="utf-8").startswith("Gün raporu — ")


def test_weekly_and_ats_cards_are_always_visible(qtbot, engine):
    tab = _make_tab(qtbot, engine)

    assert tab._weekly_box.isVisible()
    assert tab._ats_box.isVisible()
    assert tab._ats_label.text()  # profil yoksa da bir açıklama var


def test_streak_card_is_visible(qtbot, engine):
    tab = _make_tab(qtbot, engine)
    assert tab._streak_box.isVisible()
    assert tab._streak_label.text().startswith("Seri:")


def test_insight_card_is_visible_and_states_insufficient_data(qtbot, engine):
    tab = _make_tab(qtbot, engine)
    assert tab._insight_box.isVisible()
    assert "henüz gönderilmiş başvuru yok" in tab._insight_label.text()


def test_every_dashboard_card_is_placed_in_the_layout(qtbot, engine):
    """Kart oluşturulup düzene eklenmezse ekranda görünmez, üst köşede boş çerçeve kalır."""
    from PySide6.QtWidgets import QFrame

    tab = _make_tab(qtbot, engine)

    def in_layout(widget, layout):
        for i in range(layout.count()):
            item = layout.itemAt(i)
            if item.widget() is widget:
                return True
            if item.layout() is not None and in_layout(widget, item.layout()):
                return True
        return False

    cards = [child for child in tab.findChildren(QFrame) if child.parent() is tab]
    orphans = [c for c in cards if not in_layout(c, tab.layout())]
    assert orphans == []
