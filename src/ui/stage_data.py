"""Başvuru notu ve aşaması (salt bilgi) — PySide6 İÇERMEZ, GÖNDERİM YAPMAZ.

`Application.note` / `Application.stage` yalnızca kullanıcının kendi takibi içindir. Bu modül
`status`, onay veya gönderim alanlarına HİÇ dokunmaz; `smtp_sender`/kuyruk/işçi kodu bu iki
alanı okumaz.
"""
import logging
from typing import Optional

from sqlmodel import Session

from src.core.models import Application

logger = logging.getLogger(__name__)

STAGE_INTERVIEW = "interview_planned"
STAGE_OFFER = "offer"
STAGE_REJECTED = "out"
STAGE_OTHER = "other"

#: (görünen etiket, saklanan değer); `None` = aşama yok.
STAGE_CHOICES: tuple[tuple[str, Optional[str]], ...] = (
    ("Yok", None),
    ("Görüşme planlandı", STAGE_INTERVIEW),
    ("Teklif", STAGE_OFFER),
    ("Elendi", STAGE_REJECTED),
    ("Diğer", STAGE_OTHER),
)
VALID_STAGES = frozenset(value for _, value in STAGE_CHOICES if value is not None)
STAGE_LABELS_TR: dict[Optional[str], str] = {value: label for label, value in STAGE_CHOICES}

MAX_NOTE_LENGTH = 2000


def set_application_note_stage(
    session: Session, application_id: int, note: Optional[str], stage: Optional[str]
) -> bool:
    """Yalnızca `note` ve `stage` alanlarını yazar (commit çağırana ait değil, burada yapılır).

    Boş/boşluk-only not `None` olur. Bilinmeyen aşama `ValueError` fırlatır. Başvuru yoksa
    `False` döner. `status`/onay/gönderim alanları değişmez.
    """
    if stage is not None and stage not in VALID_STAGES:
        raise ValueError(f"Bilinmeyen aşama: {stage}")
    application = session.get(Application, application_id)
    if application is None:
        return False
    cleaned = (note or "").strip()
    application.note = cleaned[:MAX_NOTE_LENGTH] or None
    application.stage = stage
    session.add(application)
    session.commit()
    return True


def set_application_stage(session: Session, application_id: int, stage: Optional[str]) -> bool:
    """Notu koruyarak yalnızca aşamayı yazar (Cevaplar sekmesindeki öneri kabulü için)."""
    application = session.get(Application, application_id)
    if application is None:
        return False
    return set_application_note_stage(session, application_id, application.note, stage)
