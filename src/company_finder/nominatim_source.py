"""Nominatim (OSM arama API'si) yedek kaynağı — Overpass meşgulken kullanılır.

OSM verisinin ikinci bir erişim yolu: `nominatim.openstreetmap.org` ayrı bir sunucu ve
Overpass'in yoğunluğundan bağımsız. Kullanım politikası gereği: saniyede en fazla bir
istek, anlamlı User-Agent, toplu veri çekilmez (sonuç 50 kayıtla sınırlı, 7 gün önbellekte).
Sonuçlar Overpass öğeleriyle AYNI biçimde döner (`{"tags": {...}}`), böylece
`osm_source.leads_from_elements` ikisini de aynı şekilde işler.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, Optional

import httpx

logger = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
NOMINATIM_USER_AGENT = "FlybyCV/1.0 (kisisel is basvurusu araci)"
NOMINATIM_LIMIT = 50
#: Kullanım politikası: en fazla saniyede bir istek.
MIN_INTERVAL_SECONDS = 1.1


def _to_element(place: dict[str, Any]) -> dict[str, Any]:
    extra = place.get("extratags") or {}
    tags: dict[str, str] = {"name": place.get("name") or ""}
    website = extra.get("website") or extra.get("contact:website") or extra.get("url")
    email = extra.get("email") or extra.get("contact:email")
    if website:
        tags["website"] = website
    if email:
        tags["email"] = email
    return {"tags": tags}


def fetch_nominatim_elements(
    tag: str,
    *,
    scope_params: dict[str, str],
    client: Optional[httpx.Client] = None,
    sleeper: Callable[[float], None] = time.sleep,
) -> list[dict[str, Any]]:
    """`tag` (ör. "office=engineer") için kapsam içindeki yerleri Overpass biçiminde döner.

    `scope_params`: şehir için viewbox+bounded, ülke için countrycodes. Hata olursa boş liste
    değil `httpx.HTTPError`/`ValueError` fırlatır; çağıran (OsmSource) bunu "başarısız" sayar.
    """
    key, _, value = tag.partition("=")
    params = {
        "q": f"[{key}={value}]",
        "format": "jsonv2",
        "extratags": "1",
        "limit": str(NOMINATIM_LIMIT),
        **scope_params,
    }
    sleeper(MIN_INTERVAL_SECONDS)  # kullanım politikası: istekler arası bekleme
    own_client = client is None
    http = client or httpx.Client(timeout=30.0)
    try:
        response = http.get(NOMINATIM_URL, params=params, headers={"User-Agent": NOMINATIM_USER_AGENT})
        response.raise_for_status()
        data = response.json()
    finally:
        if own_client:
            http.close()
    if not isinstance(data, list):
        raise ValueError("Nominatim beklenmeyen biçimde yanıt verdi")
    elements = [_to_element(place) for place in data if isinstance(place, dict)]
    logger.info(f"Nominatim yedeği: {tag} için {len(elements)} kayıt")
    return elements
