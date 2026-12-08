"""Yeni cevap bildirimi (Qt'siz): son görülenden sonra gelen cevapları sayar.

İlk çalıştırmada (hiç görülmemiş) mevcut cevaplar "görülmüş" sayılır, böylece kurulumda
eski cevaplar için bildirim yağmuru olmaz. Gönderim, onay ya da cevap kaydı değişmez.
"""

from __future__ import annotations

from sqlmodel import Session, func, select

from src.core.models import EmailReply
from src.core.settings import KEY_LAST_SEEN_REPLY_ID, get_setting, set_setting


def count_new_replies(session: Session) -> int:
    last_seen = int(get_setting(session, KEY_LAST_SEEN_REPLY_ID) or 0)
    max_id = session.exec(select(func.max(EmailReply.id))).one() or 0
    if last_seen == 0:
        # İlk kez: mevcut cevapları görülmüş say, bildirim üretme.
        set_setting(session, KEY_LAST_SEEN_REPLY_ID, int(max_id))
        session.commit()
        return 0
    new = session.exec(select(func.count()).select_from(EmailReply).where(EmailReply.id > last_seen)).one()
    if max_id > last_seen:
        set_setting(session, KEY_LAST_SEEN_REPLY_ID, int(max_id))
        session.commit()
    return int(new)


def format_notification(count: int) -> str:
    if count == 1:
        return "Yeni bir cevap geldi."
    return f"{count} yeni cevap geldi."
