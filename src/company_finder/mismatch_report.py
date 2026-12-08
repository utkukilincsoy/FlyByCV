"""Meslek dışı görünen firmaları listeler (SALT OKUNUR; hiçbir kayıt silinmez/değişmez).

Dışlama kelimeleri meslek paketinin `osm_name_exclude` listesinden gelir; kayıt adında bu
kelimelerden biri geçiyorsa aday olarak döner. Karar kullanıcıya aittir: liste yalnızca
bilgi içindir, silme işlemi yapılmaz.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlmodel import Session, select

from src.core.models import Company


@dataclass(frozen=True)
class MismatchCandidate:
    company_id: int
    name: str
    domain: str
    source: str
    matched_word: str


def find_mismatch_candidates(session: Session, exclude_words: list[str]) -> list[MismatchCandidate]:
    words = [w for w in (exclude_words or []) if w.strip()]
    if not words:
        return []
    found: list[MismatchCandidate] = []
    for company in session.exec(select(Company).order_by(Company.name)).all():
        lowered = (company.name or "").casefold()
        for word in words:
            if word.casefold() in lowered:
                found.append(
                    MismatchCandidate(
                        company_id=company.id,
                        name=company.name,
                        domain=company.domain,
                        source=company.source,
                        matched_word=word,
                    )
                )
                break
    return found
