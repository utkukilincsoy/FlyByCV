"""Meslek dışı görünen firmaları YALNIZCA LİSTELER (salt okunur). Hiçbir şey silmez.

Kullanım (proje kökünde):
    python scripts/list_mismatched_companies.py makine_muhendisligi
Çıktıyı inceleyip hangi firmaları kaldıracağına sen karar verirsin.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.company_finder.mismatch_report import find_mismatch_candidates
from src.core.db import get_engine, get_session
from src.core.paths import db_path
from src.core.professions import load_profession_presets


def main() -> int:
    if len(sys.argv) < 2:
        print("Kullanım: python scripts/list_mismatched_companies.py <meslek_id>")
        return 2
    profession_id = sys.argv[1]
    presets = load_profession_presets()
    if profession_id not in presets:
        print(f"Bilinmeyen meslek: {profession_id}")
        return 2
    words = presets[profession_id].osm_name_exclude
    if not words:
        print("Bu meslek için dışlama kelimesi tanımlı değil; liste boş.")
        return 0
    if not db_path().is_file():
        print("Veritabanı bulunamadı; önce uygulamayı en az bir kez açın. Hiçbir şey değiştirilmedi.")
        return 0
    with get_session(get_engine()) as session:
        candidates = find_mismatch_candidates(session, words)
    if not candidates:
        print("Adayı olan firma bulunmadı.")
        return 0
    print(f"{len(candidates)} aday (silinmedi, sadece listelendi):")
    for c in candidates:
        print(f"- id={c.company_id} | {c.name} | {c.domain} | kaynak={c.source} | kelime={c.matched_word}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
