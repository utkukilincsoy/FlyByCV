"""Sorunlar paneli veri katmanı (Qt'siz): log okuma, sıralama, maskeleme, biçimlendirme."""
from src.ui.problems_data import (
    MAX_MESSAGE_CHARS,
    Problem,
    format_problem_lines,
    problem_count_summary,
    read_recent_problems,
)

LOG = """2026-12-08 01:00:00,000 INFO src.app: normal satır
2026-12-08 01:01:00,000 WARNING src.sender.worker: gönderim bekliyor
Traceback (most recent call last):
  File "x.py", line 1
ValueError: iç ayrıntı
2026-12-08 01:02:00,000 ERROR src.inbox.service: ana@firma.com adresine ulaşılamadı
2026-12-08 01:03:00,000 CRITICAL src.core.db: veritabanı kilitli
"""


def test_reads_only_warnings_and_errors_newest_first(tmp_path):
    log = tmp_path / "flybycv.log"
    log.write_text(LOG, encoding="utf-8")

    problems = read_recent_problems(log)

    assert [p.level for p in problems] == ["CRITICAL", "ERROR", "WARNING"]
    assert problems[0].message == "veritabanı kilitli"
    assert all("normal satır" not in p.message for p in problems)
    assert all("iç ayrıntı" not in p.message for p in problems)  # traceback satırı alınmaz


def test_personal_data_is_masked_before_display(tmp_path):
    log = tmp_path / "flybycv.log"
    log.write_text(LOG, encoding="utf-8")

    problems = read_recent_problems(log)

    error = next(p for p in problems if p.level == "ERROR")
    assert "ana@firma.com" not in error.message


def test_limit_and_long_messages_are_cut(tmp_path):
    log = tmp_path / "flybycv.log"
    long_message = "x" * 500
    log.write_text(
        "\n".join(
            f"2026-12-08 01:0{i}:00,000 ERROR src.a: {long_message}" for i in range(5)
        ),
        encoding="utf-8",
    )

    problems = read_recent_problems(log, limit=2)

    assert len(problems) == 2
    assert len(problems[0].message) == MAX_MESSAGE_CHARS


def test_missing_log_file_gives_empty_list(tmp_path):
    assert read_recent_problems(tmp_path / "yok.log") == []


def test_format_lines_and_summary():
    problems = [
        Problem("2026-12-08 01:03:00", "CRITICAL", "veritabanı kilitli"),
        Problem("2026-12-08 01:01:00", "WARNING", "gönderim bekliyor"),
    ]

    assert format_problem_lines(problems) == [
        "2026-12-08 01:03:00 · Kritik: veritabanı kilitli",
        "2026-12-08 01:01:00 · Uyarı: gönderim bekliyor",
    ]
    assert problem_count_summary(problems) == "1 hata, 1 uyarı"


def test_empty_state_text_and_no_summary():
    assert format_problem_lines([]) == ["Son günlükte uyarı ya da hata yok."]
    assert problem_count_summary([]) is None
