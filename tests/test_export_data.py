"""src/ui/export_data.py testleri (Qt'siz)."""
from pathlib import Path

from src.core.db import get_session
from src.ui.export_data import HISTORY_HEADERS, build_history_rows, write_history_csv
from tests.conftest import build_application_row


def test_empty_history_has_only_header(engine):
    with get_session(engine) as session:
        rows = build_history_rows(session)
    assert rows == [list(HISTORY_HEADERS)]


def test_csv_has_bom_header_and_turkish_chars(engine, pdf_path, tmp_path):
    with get_session(engine) as session:
        build_application_row(session, domain="sirket.com", cv_pdf_path=pdf_path)
        session.commit()
    out = tmp_path / "gecmis.csv"
    with get_session(engine) as session:
        count = write_history_csv(session, out)
    assert count == 1
    raw = out.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    assert text.splitlines()[0].startswith("Şirket,Alan adı,E-posta")
    assert "sirket.com" in text
    assert Path(out).parent == tmp_path
