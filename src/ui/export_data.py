"""Başvuru geçmişini CSV'ye aktarma — PySide6 İÇERMEZ, salt okunur.

`queue_data.load_application_rows` ile aynı veriyi okur. Dosya UTF-8 BOM'lu (utf-8-sig)
yazılır ki Excel Türkçe karakterleri doğru açsın. Dosya KİŞİSEL VERİ içerir; çağıran,
proje klasörü dışında bir yol seçtirmelidir.
"""
import csv
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlmodel import Session

from src.core.timeutil import to_istanbul
from src.ui.company_data import STATUS_LABELS_TR
from src.ui.queue_data import ApplicationRow, load_application_rows

HISTORY_HEADERS: tuple[str, ...] = (
    "Şirket",
    "Alan adı",
    "E-posta",
    "Durum",
    "CV uyarlandı",
    "Etiketler",
    "Konu",
    "Oluşturulma",
    "Gönderim",
    "Cevap geldi",
    "Geri döndü",
    "Hata",
)

EXPORT_PERSONAL_DATA_WARNING = (
    "Bu dosya kişisel veri içerir (şirket e-posta adresleri, mail konuları). "
    "Güvenli bir yerde saklayın ve başkalarıyla paylaşmadan önce dikkatli olun."
)


def _fmt_dt(value: Optional[datetime]) -> str:
    return to_istanbul(value).strftime("%d.%m.%Y %H:%M") if value else ""


def _row_to_cells(row: ApplicationRow) -> list[str]:
    return [
        row.company_name,
        row.domain,
        row.email or "",
        STATUS_LABELS_TR.get(row.status, row.status),
        "Evet" if row.tailored else "Hayır",
        ", ".join(row.matched_tags),
        row.mail_subject or "",
        _fmt_dt(row.created_at),
        _fmt_dt(row.sent_at),
        "Evet" if row.has_real_reply else "Hayır",
        "Evet" if row.bounced else "Hayır",
        row.error or "",
    ]


def build_history_rows(session: Session) -> list[list[str]]:
    """Başlık satırı + her başvuru için bir satır (hepsi metin)."""
    return [list(HISTORY_HEADERS)] + [_row_to_cells(r) for r in load_application_rows(session)]


def write_history_csv(session: Session, path: Path) -> int:
    """CSV'yi `path`'e yazar (utf-8-sig); veri satırı sayısını döndürür."""
    rows = build_history_rows(session)
    with open(path, "w", encoding="utf-8-sig", newline="") as handle:
        csv.writer(handle).writerows(rows)
    return len(rows) - 1


def default_export_path(now: Optional[datetime] = None) -> Path:
    """Varsayılan dosya yolu: Belgelerim (yoksa ev klasörü) içinde."""
    home = Path.home()
    documents = home / "Documents"
    base = documents if documents.is_dir() else home
    stamp = (now or datetime.now()).strftime("%Y%m%d")
    return base / f"flybycv_basvuru_gecmisi_{stamp}.csv"
