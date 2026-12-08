"""Sorunlar paneli (Qt'siz, salt okunur): log dosyasındaki son uyarı ve hataları özetler.

Log satırları `LOG_FORMAT` ile yazılır: "<zaman> <seviye> <logger>: <mesaj>". Çok satırlı
hata izleri (traceback) yalnızca ilk satırıyla alınır. Gösterilmeden önce `redact` ile
kişisel veri (e-posta, telefon vb.) maskelenir.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from src.llm.redact import redact

_LINE_RE = re.compile(
    r"^(?P<time>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),\d{3} "
    r"(?P<level>WARNING|ERROR|CRITICAL) (?P<logger>\S+): (?P<message>.*)$"
)
_LEVEL_TR = {"WARNING": "Uyarı", "ERROR": "Hata", "CRITICAL": "Kritik"}
MAX_MESSAGE_CHARS = 200
DEFAULT_LIMIT = 10


@dataclass(frozen=True)
class Problem:
    time: str
    level: str  # "WARNING" | "ERROR" | "CRITICAL"
    message: str


def read_recent_problems(log_path: Path, limit: int = DEFAULT_LIMIT) -> list[Problem]:
    """Log dosyasındaki en yeni `limit` uyarı/hatayı, en yeni en üstte döner.

    Dosya yoksa ya da okunamazsa boş liste döner (panel sessizce boş görünür, çökmez).
    """
    try:
        text = log_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    problems: list[Problem] = []
    for line in text.splitlines():
        match = _LINE_RE.match(line)
        if match is None:
            continue
        message = redact(match.group("message")).strip()
        if len(message) > MAX_MESSAGE_CHARS:
            message = message[: MAX_MESSAGE_CHARS - 1] + "…"
        problems.append(Problem(match.group("time"), match.group("level"), message))
    return list(reversed(problems))[:limit]


def format_problem_lines(problems: list[Problem]) -> list[str]:
    """Türkçe satırlar. Sorun yoksa tek bir olumlu satır döner."""
    if not problems:
        return ["Son günlükte uyarı ya da hata yok."]
    return [f"{p.time} · {_LEVEL_TR.get(p.level, p.level)}: {p.message}" for p in problems]


def problem_count_summary(problems: list[Problem]) -> Optional[str]:
    """Kısa bir özet ("3 hata, 2 uyarı"). Hiç sorun yoksa None."""
    if not problems:
        return None
    errors = sum(1 for p in problems if p.level in ("ERROR", "CRITICAL"))
    warnings = sum(1 for p in problems if p.level == "WARNING")
    parts = []
    if errors:
        parts.append(f"{errors} hata")
    if warnings:
        parts.append(f"{warnings} uyarı")
    return ", ".join(parts)
