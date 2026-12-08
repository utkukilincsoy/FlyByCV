"""Takip maili taslağı: SABİT Türkçe şablon (Qt'siz). LLM yok, gönderim yok, veritabanı yazımı yok.

Taslak yalnızca panoya kopyalanır; kullanıcı kendi mail istemcisinde düzenleyip gönderir.
"""
from datetime import datetime
from typing import Optional

FOLLOWUP_SUBJECT_TEMPLATE = "Başvurum hakkında takip - {company}"
FOLLOWUP_BODY_TEMPLATE = (
    "Merhaba,\n\n"
    "{date_sentence}\n"
    "Başvurumun değerlendirme durumu hakkında bilgi alabilir miyim?\n\n"
    "Zaman ayırdığınız için teşekkür ederim.\n\n"
    "Saygılarımla"
)
DATE_KNOWN_SENTENCE = "{date} tarihinde {company} için başvuru mailimi gönderdim."
DATE_UNKNOWN_SENTENCE = "{company} için daha önce bir başvuru mailimi ilettim."


def format_send_date(sent_at: Optional[datetime]) -> Optional[str]:
    return sent_at.strftime("%d.%m.%Y") if sent_at is not None else None


def build_followup_draft(company_name: str, sent_at: Optional[datetime]) -> str:
    """Konu + gövde tek metin olarak (ilk satır "Konu: ..."). Aynı girdi her zaman aynı çıktı."""
    company = (company_name or "").strip() or "şirketiniz"
    date = format_send_date(sent_at)
    sentence = (
        DATE_KNOWN_SENTENCE.format(date=date, company=company)
        if date
        else DATE_UNKNOWN_SENTENCE.format(company=company)
    )
    subject = FOLLOWUP_SUBJECT_TEMPLATE.format(company=company)
    return f"Konu: {subject}\n\n" + FOLLOWUP_BODY_TEMPLATE.format(date_sentence=sentence)
