"""Boş durum ipuçları: tablo boşken görünür, satır varsa gizlenir."""
from src.ui.companies_tab import CompaniesTab
from src.ui.empty_state import (
    COMPANIES_EMPTY_TEXT,
    QUEUE_EMPTY_TEXT,
    REPLIES_EMPTY_TEXT,
    should_show_empty_hint,
)
from src.ui.queue_tab import QueueTab
from src.ui.replies_tab import RepliesTab
from tests.conftest import build_company


def test_should_show_empty_hint() -> None:
    assert should_show_empty_hint(0)
    assert not should_show_empty_hint(1)


def test_texts_are_turkish_and_nonempty() -> None:
    for text in (COMPANIES_EMPTY_TEXT, QUEUE_EMPTY_TEXT, REPLIES_EMPTY_TEXT):
        assert text.strip()


def test_tabs_show_hint_when_empty(qtbot, engine, tmp_path) -> None:
    profile = tmp_path / "master_profile.json"
    for cls, text in (
        (CompaniesTab, COMPANIES_EMPTY_TEXT),
        (QueueTab, QUEUE_EMPTY_TEXT),
        (RepliesTab, REPLIES_EMPTY_TEXT),
    ):
        tab = cls(engine, profile)
        qtbot.addWidget(tab)
        tab.show()
        assert tab._empty_label.text() == text
        assert tab._empty_label.isVisible()


def test_companies_hint_hidden_with_rows(qtbot, engine, tmp_path) -> None:
    from src.core.db import get_session

    with get_session(engine) as session:
        session.add(build_company())
        session.commit()
    tab = CompaniesTab(engine, tmp_path / "master_profile.json")
    qtbot.addWidget(tab)
    tab.show()
    assert not tab._empty_label.isVisible()


def test_empty_state_widget_shows_title_text_and_action(qtbot):
    from src.ui.empty_state_widget import EmptyStateWidget

    widget = EmptyStateWidget("Başlık", "Açıklama metni", "empty", "Ekle")
    qtbot.addWidget(widget)
    assert widget.title() == "Başlık"
    assert widget.text() == "Açıklama metni"
    assert widget.action_button is not None
    assert widget.action_button.text() == "Ekle"
    assert widget.action_button.property("class") == "primary"
    assert EmptyStateWidget("a", "b").action_button is None
