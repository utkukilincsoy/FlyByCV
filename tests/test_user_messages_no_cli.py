"""Kullanıcıya gösterilen mesajlarda terminal komutu geçmemeli (uygulama içi yönlendirme)."""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    "src/autopilot/runner.py",
    "src/ui/queue_tab.py",
    "src/sender/worker.py",
    "src/inbox/service.py",
    "src/sender/queue.py",
]


@pytest.mark.parametrize("rel", FILES)
def test_no_cli_command_in_user_messages(rel: str) -> None:
    text = (ROOT / rel).read_text(encoding="utf-8")
    assert "python scripts" not in text
