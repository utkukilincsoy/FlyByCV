"""Şirketler / Onay Kuyruğu / Cevaplar sekmelerinin boş durum ipuçları (Qt'siz)."""

COMPANIES_EMPTY_TEXT = (
    "Henüz şirket yok. \"Şirket ekle\" ile elle ekleyin ya da \"Excel/CSV içe aktar\" ile bir liste yükleyin."
)
QUEUE_EMPTY_TEXT = (
    "Onay kuyruğu boş. Şirketler sekmesinden başvuru hazırlayın; hazırlananlar burada "
    "onayınızı bekler."
)
REPLIES_EMPTY_TEXT = (
    "Henüz cevap yok. Mail gönderildikten sonra gelen cevaplar burada görünür; "
    "\"Şimdi kontrol et\" ile gelen kutusunu yoklayabilirsiniz."
)


def should_show_empty_hint(row_count: int) -> bool:
    """Tablo boşsa ipucu gösterilir, satır varsa gizlenir."""
    return row_count <= 0
