"""Dashboard sekmesinin veri katmanı — PySide6 İÇERMEZ (bkz. `src/ui/replies_data.py`).

**Test modundaki gönderimler istatistiklere hiç KARIŞMAZ, bilinçli bir filtreye gerek yok:**
test modu `Application` kaydına HİÇ dokunmuyor (`status` "queued" kalır, `sent_at` boş kalır —
bkz. `src/sender/smtp_sender.py` modül docstring'i, "Ctrl+C / çökme koruması" bölümünden önceki
paragraf). Bu yüzden `Application.status`/`sent_at` üzerinden sayılan her rakam zaten yalnızca
GERÇEK gönderimleri kapsıyor.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable, Optional

from sqlmodel import Session, select

from src.core.models import (
    STATUS_APPROVED,
    STATUS_FAILED,
    STATUS_QUEUED,
    STATUS_REJECTED,
    STATUS_SENDING,
    STATUS_SENT,
    CLASSIFIED_BY_USER,
    REPLY_BOUNCE,
    REPLY_PENDING,
    Application,
    BlockedDomain,
    Company,
    EmailReply,
    utcnow,
)
from src.inbox.categories import REPLY_LABELS_TR
from src.ui.company_data import STATUS_LABELS_TR
from src.ui.queue_data import is_followup_due, load_application_rows
from src.ui.stage_data import (
    STAGE_INTERVIEW,
    STAGE_LABELS_TR,
    STAGE_OFFER,
    STAGE_OTHER,
    STAGE_REJECTED,
)

#: Başvuru durumu sayımının gösterileceği sabit sıra (kuyruktan gönderilmişe/reddedilmişe doğru).
STATUS_ORDER: tuple[str, ...] = (
    STATUS_QUEUED,
    STATUS_APPROVED,
    STATUS_SENDING,
    STATUS_SENT,
    STATUS_REJECTED,
    STATUS_FAILED,
)
#: Cevap kategorisi sayımının gösterileceği sabit sıra (`REPLY_LABELS_TR`'nin kendi sırası).
CATEGORY_ORDER: tuple[str, ...] = tuple(REPLY_LABELS_TR)

EMPTY_STATE_TEXT = (
    "Henüz hiç şirket eklenmedi. Şirketler sekmesinden şirket ekleyip başvuru hazırladıkça "
    "istatistikler burada görünecek."
)


@dataclass(frozen=True)
class DashboardStats:
    """Dashboard'da gösterilen tüm sayılar; tek bir kısa ömürlü oturumla bir kerede toplanır."""

    total_companies: int
    companies_with_email: int
    status_counts: dict[str, int]
    reply_counts: dict[str, int]

    @property
    def has_data(self) -> bool:
        """Hiç şirket eklenmemişse Dashboard boş kutular yerine `EMPTY_STATE_TEXT` göstermeli."""
        return self.total_companies > 0


def load_dashboard_stats(session: Session) -> DashboardStats:
    """Tüm istatistikleri tek seferde toplar.

    GUI iş parçacığında, kısa ömürlü bir oturumla çağrılır (diğer sekmelerin `reload()`
    kalıbıyla aynı). Bu projenin ölçeğinde (tek kullanıcı) tüm satırları çekip Python'da
    saymak yeterli — `rate_limiter.py`deki gibi, `func.count()`e gerek yok.
    """
    companies = session.exec(select(Company)).all()
    applications = session.exec(select(Application)).all()
    replies = session.exec(select(EmailReply)).all()

    status_counts = {status: 0 for status in STATUS_ORDER}
    for application in applications:
        status_counts[application.status] = status_counts.get(application.status, 0) + 1

    reply_counts = {category: 0 for category in CATEGORY_ORDER}
    for reply in replies:
        reply_counts[reply.category] = reply_counts.get(reply.category, 0) + 1

    return DashboardStats(
        total_companies=len(companies),
        companies_with_email=sum(1 for company in companies if company.email),
        status_counts=status_counts,
        reply_counts=reply_counts,
    )


def format_company_lines(stats: DashboardStats) -> list[str]:
    return [
        f"Toplam şirket: {stats.total_companies}",
        f"E-posta adresi bulunan: {stats.companies_with_email}",
    ]


def format_status_lines(stats: DashboardStats) -> list[str]:
    return [f"{STATUS_LABELS_TR[status]}: {stats.status_counts[status]}" for status in STATUS_ORDER]


def format_reply_lines(stats: DashboardStats) -> list[str]:
    return [f"{REPLY_LABELS_TR[category]}: {stats.reply_counts[category]}" for category in CATEGORY_ORDER]


#: Hunide "son N gün" penceresi.
FUNNEL_RECENT_DAYS = 7


@dataclass(frozen=True)
class FunnelStats:
    """Başvuru hunisi: yalnızca mevcut verilerden, salt okunur hesaplanır (şema değişikliği yok)."""

    sent: int
    replied: int
    bounced: int
    blocked_domains: int
    sent_last_7_days: int


def load_funnel_stats(session: Session, now: Optional[datetime] = None) -> FunnelStats:
    """Gönderilen / cevaplanan / geri dönen / engelli alan adı / son 7 gün gönderim sayıları.

    "Cevaplanan": en az bir bounce OLMAYAN cevabı olan başvuru sayısı (başvuru başına bir kez).
    """
    cutoff = (now or utcnow()) - timedelta(days=FUNNEL_RECENT_DAYS)
    applications = session.exec(select(Application)).all()
    sent = [a for a in applications if a.status == STATUS_SENT]
    replies = session.exec(select(EmailReply)).all()
    replied_ids = {r.application_id for r in replies if r.category != REPLY_BOUNCE}
    return FunnelStats(
        sent=len(sent),
        replied=len(replied_ids),
        bounced=sum(1 for a in applications if a.bounced_at is not None),
        blocked_domains=len(session.exec(select(BlockedDomain)).all()),
        sent_last_7_days=sum(1 for a in sent if a.sent_at is not None and a.sent_at >= cutoff),
    )


def format_funnel_lines(funnel: FunnelStats) -> list[str]:
    return [
        f"Gönderilen: {funnel.sent}",
        f"Cevap gelen: {funnel.replied}",
        f"Geri dönen (teslim edilemeyen): {funnel.bounced}",
        f"Engelli alan adı: {funnel.blocked_domains}",
        f"Son {FUNNEL_RECENT_DAYS} günde gönderilen: {funnel.sent_last_7_days}",
    ]


#: "Aşama dağılımı" sıralaması (etiketler `stage_data.STAGE_LABELS_TR`'den); "Yok" en sonda.
STAGE_DISTRIBUTION_ORDER: tuple[Optional[str], ...] = (
    STAGE_INTERVIEW,
    STAGE_OFFER,
    STAGE_REJECTED,
    STAGE_OTHER,
    None,
)


def count_stages(stages: Iterable[Optional[str]]) -> dict[Optional[str], int]:
    """Saf sayım: bilinen aşamalar kendi anahtarına, bilinmeyen değerler "Diğer"e, None "Yok"a düşer."""
    counts: dict[Optional[str], int] = {stage: 0 for stage in STAGE_DISTRIBUTION_ORDER}
    for stage in stages:
        key = stage if stage in counts else STAGE_OTHER
        counts[key] += 1
    return counts


def load_stage_counts(session: Session) -> dict[Optional[str], int]:
    """Salt okunur: tüm başvuruların `stage` değerlerini sayar."""
    return count_stages(session.exec(select(Application.stage)).all())


def format_stage_lines(counts: dict[Optional[str], int]) -> list[str]:
    return [f"{STAGE_LABELS_TR[stage]}: {counts.get(stage, 0)}" for stage in STAGE_DISTRIBUTION_ORDER]


@dataclass(frozen=True)
class TodayTodo:
    """"Bugün ne yapmalıyım?" kartının sayıları (salt okunur, hiçbir şey yazmaz/göndermez)."""

    queued_for_approval: int
    followups_due: int
    unclassified_replies: int

    @property
    def total(self) -> int:
        return self.queued_for_approval + self.followups_due + self.unclassified_replies


NOTHING_TODO_TEXT = "Bugün için bekleyen bir iş yok."


def load_today_todo(session: Session, now: Optional[datetime] = None) -> TodayTodo:
    """Onay bekleyen başvurular, takibi gelenler (`is_followup_due`) ve sınıflanmamış
    ("Bekliyor/Süreçte", kullanıcı elle düzeltmemiş) cevaplar."""
    moment = now or utcnow()
    rows = load_application_rows(session)
    replies = session.exec(select(EmailReply.category, EmailReply.classified_by)).all()
    return TodayTodo(
        queued_for_approval=sum(1 for row in rows if row.status == STATUS_QUEUED),
        followups_due=sum(1 for row in rows if is_followup_due(row, now=moment)),
        unclassified_replies=sum(
            1 for category, by in replies if category == REPLY_PENDING and by != CLASSIFIED_BY_USER
        ),
    )


def format_today_lines(todo: TodayTodo) -> list[str]:
    return [
        f"Onay bekleyen başvuru: {todo.queued_for_approval}",
        f"Takibi gelen başvuru: {todo.followups_due}",
        f"Sınıflanmamış cevap: {todo.unclassified_replies}",
    ]
