"""Neyin işe yaradığı (Qt'siz, salt okunur): gruplara göre cevap oranı.

Gruplar: şehir ve şirket kaynağı. Bir başvuru, en az bir "teslim edilemeyen" olmayan cevap
almışsa "cevap gelen" sayılır. Küçük örneklem (MIN_SAMPLE altı) oranı yanıltıcı olacağı
için "yetersiz veri" olarak gösterilir.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlmodel import Session, select

from src.core.models import REPLY_BOUNCE, Application, Company, EmailReply, STATUS_SENT

MIN_SAMPLE = 3


@dataclass(frozen=True)
class GroupRate:
    label: str
    sent: int
    replied: int

    @property
    def rate(self) -> float:
        return self.replied / self.sent if self.sent else 0.0


def _rates(session: Session, key) -> list[GroupRate]:
    rows = session.exec(
        select(Application, Company).where(Application.company_id == Company.id, Application.status == STATUS_SENT)
    ).all()
    replied_app_ids = set(
        session.exec(select(EmailReply.application_id).where(EmailReply.category != REPLY_BOUNCE)).all()
    )
    groups: dict[str, list[int]] = {}
    for application, company in rows:
        label = key(company) or "Bilinmiyor"
        stats = groups.setdefault(label, [0, 0])
        stats[0] += 1
        if application.id in replied_app_ids:
            stats[1] += 1
    return [GroupRate(label, sent, replied) for label, (sent, replied) in groups.items()]


def rates_by_city(session: Session) -> list[GroupRate]:
    return sorted(_rates(session, lambda c: (c.city or "").strip()), key=lambda g: (-g.rate, -g.sent))


def rates_by_source(session: Session) -> list[GroupRate]:
    return sorted(_rates(session, lambda c: (c.source or "").strip()), key=lambda g: (-g.rate, -g.sent))


def format_insight_lines(title: str, groups: list[GroupRate], top: int = 3) -> list[str]:
    if not groups:
        return [f"{title}: henüz gönderilmiş başvuru yok."]
    lines = [title]
    reliable = [g for g in groups if g.sent >= MIN_SAMPLE]
    if not reliable:
        lines.append(f"Yetersiz veri (her grupta en az {MIN_SAMPLE} başvuru gerekli).")
        return lines
    for group in reliable[:top]:
        lines.append(f"{group.label}: %{round(group.rate * 100)} ({group.replied}/{group.sent})")
    return lines
