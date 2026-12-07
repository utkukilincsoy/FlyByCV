"""Sekme başlığı biçimlendirme (Qt'siz)."""


def format_tab_title(base: str, count: int) -> str:
    """`count` sıfırdan büyükse "Onay Kuyruğu (5)", değilse yalnızca `base`."""
    return f"{base} ({count})" if count > 0 else base
