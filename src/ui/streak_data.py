"""Başvuru serisi ve rozetler (Qt'siz, salt okunur).

Seri: Türkiye gününe göre, bugün ya da dün biten ve her günü en az bir gönderim içeren
ardışık gün sayısı. Rozetler: toplam gönderim, ilk cevap ve ilk mülakat kilometre taşları.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time, timedelta

from sqlmodel import Session, func, select

from src.core.models import REPLY_INTERVIEW, Application, EmailReply
from src.core.timeutil import combine_istanbul, to_naive_utc

SERIES_LOOKBACK_DAYS = 90
SENT_MILESTONES = (1, 10, 50, 100)


@dataclass(frozen=True)
class Streak:
    current_days: int
    total_sent: int
    badges: tuple[str, ...]


def _sent_on(session: Session, day: date) -> int:
    start = to_naive_utc(combine_istanbul(day, time(0, 0)))
    end = to_naive_utc(combine_istanbul(day + timedelta(days=1), time(0, 0)))
    return len(
        session.exec(
            select(Application.id).where(Application.sent_at >= start, Application.sent_at < end)
        ).all()
    )


def current_streak(session: Session, today: date) -> int:
    """Bugün ya da dün biten ardışık gönderim günleri. Gün kesintisizse sayı artar."""
    day = today
    if _sent_on(session, day) == 0:
        day = today - timedelta(days=1)  # bugün henüz başvuru yoksa seri dünden devam eder
    count = 0
    for _ in range(SERIES_LOOKBACK_DAYS):
        if _sent_on(session, day) == 0:
            break
        count += 1
        day -= timedelta(days=1)
    return count


def build_streak(session: Session, today: date) -> Streak:
    total = session.exec(select(func.count()).select_from(Application).where(Application.sent_at.is_not(None))).one()
    has_reply = session.exec(select(EmailReply.id).limit(1)).first() is not None
    has_interview = session.exec(
        select(EmailReply.id).where(EmailReply.category == REPLY_INTERVIEW).limit(1)
    ).first() is not None
    badges = [f"{m} gönderim" for m in SENT_MILESTONES if total >= m]
    if has_reply:
        badges.append("İlk cevap")
    if has_interview:
        badges.append("İlk mülakat")
    return Streak(current_days=current_streak(session, today), total_sent=int(total), badges=tuple(badges))


def format_streak_lines(streak: Streak) -> list[str]:
    lines = [
        f"Seri: {streak.current_days} gün üst üste başvuru" if streak.current_days else "Seri: henüz yok",
        f"Toplam gönderim: {streak.total_sent}",
    ]
    lines.append("Rozetler: " + (", ".join(streak.badges) if streak.badges else "henüz yok"))
    return lines
