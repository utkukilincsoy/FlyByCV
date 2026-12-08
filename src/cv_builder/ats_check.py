"""ATS hazırlık kontrolü (salt okunur): profilde CV'yi zayıflatan eksik bölümleri bulur.

CLAUDE.md'deki ATS başlıkları (Özet, Deneyim, Eğitim, Projeler, Yetenekler, Sertifikalar)
temel alınır. Profili DEĞİŞTİRMEZ ve LLM kullanmaz; sadece uyarı üretir.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from src.cv_builder.profile_loader import MasterProfile

Severity = Literal["zorunlu", "öneri"]


@dataclass(frozen=True)
class AtsIssue:
    section: str
    severity: Severity
    message: str


def ats_issues(profile: MasterProfile) -> list[AtsIssue]:
    issues: list[AtsIssue] = []
    info = profile.personal_info
    if not (info.email or "").strip():
        issues.append(AtsIssue("İletişim", "zorunlu", "E-posta adresi yok."))
    if not (info.phone or "").strip():
        issues.append(AtsIssue("İletişim", "öneri", "Telefon numarası eklenirse işverenler ulaşabilir."))
    if not any((text or "").strip() for text in profile.summaries.values()):
        issues.append(AtsIssue("Özet", "zorunlu", "Özet metni yok; ATS'in ilk okuduğu bölüm boş kalır."))
    if not profile.experience:
        issues.append(AtsIssue("Deneyim", "öneri", "Deneyim maddesi yok. Staj ve gönüllü işler de eklenebilir."))
    if not profile.education:
        issues.append(AtsIssue("Eğitim", "zorunlu", "Eğitim bilgisi yok."))
    if not profile.skills:
        issues.append(AtsIssue("Yetenekler", "zorunlu", "Yetenek listesi boş; anahtar kelime eşleşmesi zayıflar."))
    if not profile.projects:
        issues.append(AtsIssue("Projeler", "öneri", "Proje eklenirse teknik özgeçmiş güçlenir."))
    if not profile.achievements:
        issues.append(AtsIssue("Sertifikalar", "öneri", "Sertifika ya da başarı eklenebilir."))
    return issues


def format_ats_lines(issues: list[AtsIssue]) -> list[str]:
    if not issues:
        return ["ATS hazırlığı tamam: zorunlu bölümlerin hepsi dolu."]
    return [
        f"[{'Zorunlu' if i.severity == 'zorunlu' else 'Öneri'}] {i.section}: {i.message}"
        for i in issues
    ]
