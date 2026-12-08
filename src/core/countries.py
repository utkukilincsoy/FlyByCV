"""Ülke listesi (`presets/countries.json`): yurt dışı staj keşfi için ülke seçimi.

`cities.py` ile aynı ilke: salt okunur, uygulama çalışırken ağa çıkılmaz, bozuk dosya
uygulamayı çökertmez (boş liste döner ve uyarı loglanır).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, field_validator

from src.core.paths import resource_dir

logger = logging.getLogger(__name__)


class CountryPreset(BaseModel):
    id: str  # ISO 3166-1 alpha-2, büyük harf ("DE")
    name_tr: str
    name_en: str

    @field_validator("id")
    @classmethod
    def id_is_iso2(cls, value: str) -> str:
        if not (len(value) == 2 and value.isalpha() and value.isupper()):
            raise ValueError("id ISO 3166-1 alpha-2 olmalı (ör. 'DE')")
        return value


def countries_path() -> Path:
    return resource_dir() / "presets" / "countries.json"


def load_countries(path: Optional[Path] = None) -> dict[str, CountryPreset]:
    """`ISO kodu -> CountryPreset`. Dosya yok/bozuk ise uyarı loglayıp boş sözlük döner."""
    file_path = path if path is not None else countries_path()
    if not file_path.is_file():
        logger.warning(f"Ülke listesi dosyası bulunamadı: {file_path}")
        return {}
    try:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        logger.warning(f"Ülke listesi okunamadı: {file_path}: {e}")
        return {}
    entries = raw.get("countries") if isinstance(raw, dict) else None
    if not isinstance(entries, list):
        logger.warning(f"Ülke listesi beklenen şemada değil: {file_path}")
        return {}
    countries: dict[str, CountryPreset] = {}
    for entry in entries:
        try:
            country = CountryPreset.model_validate(entry)
        except Exception as e:
            logger.warning(f"Ülke kaydı şemaya uymuyor, atlandı: {entry!r}: {e}")
            continue
        countries.setdefault(country.id, country)
    return countries
