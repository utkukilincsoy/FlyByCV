"""Başvuru notu/aşaması: şema göçü, kayıt-okuma turu ve düzenleyici (gönderime dokunmaz)."""
import pytest
from sqlalchemy import inspect, text
from sqlmodel import SQLModel, create_engine

from src.core.db import configure_sqlite_engine, ensure_columns, get_session, init_db
from src.core.models import STATUS_QUEUED, Application
from src.ui.queue_data import load_application_rows
from src.ui.queue_preview import QueuePreviewPanel
from src.ui.stage_data import (
    STAGE_CHOICES,
    STAGE_INTERVIEW,
    set_application_note_stage,
    set_application_stage,
)
from tests.conftest import build_application_row


def test_old_schema_db_gets_new_columns_without_data_loss(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    configure_sqlite_engine(engine)
    SQLModel.metadata.create_all(engine)
    pdf = tmp_path / "cv.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    with get_session(engine) as session:
        build_application_row(session, domain="eski.com", cv_pdf_path=pdf, mail_subject="Eski konu")
        session.commit()
    with engine.begin() as conn:  # eski şemayı taklit et
        conn.execute(text('ALTER TABLE "application" DROP COLUMN "note"'))
        conn.execute(text('ALTER TABLE "application" DROP COLUMN "stage"'))
    cols = {c["name"] for c in inspect(engine).get_columns("application")}
    assert "note" not in cols and "stage" not in cols

    ensure_columns(engine)

    cols = {c["name"] for c in inspect(engine).get_columns("application")}
    assert {"note", "stage"} <= cols
    with get_session(engine) as session:
        loaded = session.get(Application, 1)
        assert loaded.mail_subject == "Eski konu"
        assert loaded.status == STATUS_QUEUED
        assert loaded.note is None and loaded.stage is None


def test_note_and_stage_round_trip_and_status_untouched(engine, pdf_path):
    with get_session(engine) as session:
        app, _ = build_application_row(session, domain="a.com", cv_pdf_path=pdf_path)
        session.commit()
        app_id = app.id
    with get_session(engine) as session:
        assert set_application_note_stage(session, app_id, "  Salı aranacak  ", STAGE_INTERVIEW)
    with get_session(engine) as session:
        app = session.get(Application, app_id)
        assert (app.note, app.stage) == ("Salı aranacak", STAGE_INTERVIEW)
        assert app.status == STATUS_QUEUED and app.sent_at is None
        row = load_application_rows(session)[0]
        assert (row.note, row.stage) == ("Salı aranacak", STAGE_INTERVIEW)
    with get_session(engine) as session:
        assert set_application_stage(session, app_id, None)
        assert session.get(Application, app_id).note == "Salı aranacak"
        assert session.get(Application, app_id).stage is None


def test_invalid_stage_and_missing_application(engine):
    with get_session(engine) as session:
        with pytest.raises(ValueError):
            set_application_note_stage(session, 1, "x", "bilinmeyen")
        assert set_application_note_stage(session, 999, "x", None) is False


def test_stage_choices_are_the_five_turkish_labels():
    assert [label for label, _ in STAGE_CHOICES] == [
        "Yok", "Görüşme planlandı", "Teklif", "Elendi", "Diğer"
    ]


def test_preview_editor_emits_save_signal(qtbot, engine, pdf_path):
    with get_session(engine) as session:
        build_application_row(session, domain="a.com", cv_pdf_path=pdf_path)
        session.commit()
        row = load_application_rows(session)[0]
    panel = QueuePreviewPanel()
    qtbot.addWidget(panel)
    assert not panel._save_note_button.isEnabled()
    panel.show_row(row, identity_email="ben@x.com", test_mode=True)
    panel._note_edit.setPlainText("not")
    panel._stage_combo.setCurrentIndex(panel._stage_combo.findData(STAGE_INTERVIEW))
    with qtbot.waitSignal(panel.note_stage_save_requested) as blocker:
        panel._save_note_button.click()
    assert blocker.args == [row.id, "not", STAGE_INTERVIEW]
