"""Gün raporu: seçilen günde ne olduğunu özetler. Qt'siz, salt okuma.

Sayılanlar (Türkiye günü, `timeutil.combine_istanbul` ile UTC aralığına çevrilir):
- gerçek gönderilen başvurular (`sent_at` o gün),
- test modunda gönderilen (`test_sent_at` o gün),
- teslim edilemeyen (`bounced_at` o gün),
- gelen cevaplar (`EmailReply.received_at` o gün) ve bunların mülakat olanları.

Gönderim, onay ya da veritabanı değişikliği YOKTUR; yalnızca okur.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Optional

from sqlmodel import Session, select

from src.core.models import REPLY_INTERVIEW, Application, EmailReply
from src.core.timeutil import combine_istanbul, to_naive_utc


@dataclass(frozen=True)
class DailyReport:
    day: date
    sent: int
    test_sent: int
    bounced: int
    replies: int
    interview_replies: int


def _day_bounds_utc(day: date) -> tuple[datetime, datetime]:
    """Türkiye gününün başlangıcı ve bir sonraki günün başlangıcı (naive UTC)."""
    start_local = combine_istanbul(day, time(0, 0))
    end_local = combine_istanbul(day + timedelta(days=1), time(0, 0))
    return to_naive_utc(start_local), to_naive_utc(end_local)


def _count_in(session: Session, column, start: datetime, end: datetime) -> int:
    return len(session.exec(select(Application.id).where(column >= start, column < end)).all())


def build_daily_report(session: Session, day: date) -> DailyReport:
    start, end = _day_bounds_utc(day)
    sent = _count_in(session, Application.sent_at, start, end)
    test_sent = _count_in(session, Application.test_sent_at, start, end)
    bounced = _count_in(session, Application.bounced_at, start, end)
    replies = session.exec(
        select(EmailReply.id).where(EmailReply.received_at >= start, EmailReply.received_at < end)
    ).all()
    interview = session.exec(
        select(EmailReply.id).where(
            EmailReply.received_at >= start,
            EmailReply.received_at < end,
            EmailReply.category == REPLY_INTERVIEW,
        )
    ).all()
    return DailyReport(
        day=day,
        sent=sent,
        test_sent=test_sent,
        bounced=bounced,
        replies=len(replies),
        interview_replies=len(interview),
    )


def format_daily_report_lines(report: DailyReport, *, test_mode: Optional[bool] = None) -> list[str]:
    """Raporu Türkçe satırlara çevirir. Test modu bilgisi verilirse gönderim satırı buna göre yazılır."""
    if test_mode is True:
        sent_line = f"Test maili gönderildi: {report.test_sent} (yalnızca kendi adresine)"
    elif test_mode is False:
        sent_line = f"Gönderilen başvuru: {report.sent}"
    else:
        sent_line = f"Gönderilen başvuru: {report.sent} · Test maili: {report.test_sent}"
    return [
        f"Gün raporu — {report.day.strftime('%d.%m.%Y')}",
        sent_line,
        f"Teslim edilemeyen: {report.bounced}",
        f"Gelen cevap: {report.replies} (mülakat: {report.interview_replies})",
    ]
