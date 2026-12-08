"""Overpass çökünce Nominatim yedeği (ağ yok: httpx.MockTransport)."""
import httpx

from src.company_finder.nominatim_source import _to_element
from src.company_finder.osm_source import OsmCountrySource, OsmSource
from src.core.cities import CityPreset
from src.core.countries import CountryPreset
from src.core.professions import load_profession_presets

MAKINE = load_profession_presets()["makine_muhendisligi"]
ANKARA = CityPreset(id="06", name_tr="Ankara", iso_code="TR-06",
                    bbox=(32.4, 39.7, 33.2, 40.2), center=(32.85, 39.93))


def _nominatim_place(name, website=None, email=None):
    extra = {}
    if website:
        extra["website"] = website
    if email:
        extra["email"] = email
    return {"name": name, "extratags": extra}


def _client(overpass_status, nominatim_payload=None, nominatim_status=200, seen=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        if request.url.host.startswith("nominatim"):
            return httpx.Response(nominatim_status, json=nominatim_payload or [])
        return httpx.Response(overpass_status, text="busy")
    return httpx.Client(transport=httpx.MockTransport(handler))


def _no_sleep(_seconds):
    return None


def test_overpass_down_falls_back_to_nominatim_and_yields_companies(tmp_path):
    payload = [_nominatim_place("Pars Makina", website="https://parsmakina.com/"),
               _nominatim_place("Sez-En Mühendislik", email="info@sezen.com.tr")]
    source = OsmSource(MAKINE, ANKARA, client=_client(504, payload), cache_directory=tmp_path)

    leads = list(source.discover(sleeper=_no_sleep))

    assert source.failed is False
    assert {lead.name for lead in leads} == {"Pars Makina", "Sez-En Mühendislik"}


def test_when_both_services_fail_the_source_is_marked_failed(tmp_path):
    source = OsmSource(MAKINE, ANKARA, client=_client(504, nominatim_status=503), cache_directory=tmp_path)

    assert list(source.discover(sleeper=_no_sleep)) == []
    assert source.failed is True


def test_city_fallback_uses_bounded_viewbox(tmp_path):
    seen = []
    source = OsmSource(MAKINE, ANKARA, client=_client(504, [], seen=seen), cache_directory=tmp_path)
    list(source.discover(sleeper=_no_sleep))

    nominatim = [r for r in seen if r.url.host.startswith("nominatim")]
    assert nominatim, "Nominatim'e istek gitmedi"
    params = dict(nominatim[0].url.params)
    assert params["viewbox"] == "32.4,40.2,33.2,39.7"
    assert params["bounded"] == "1"


def test_country_fallback_uses_country_code(tmp_path):
    seen = []
    de = CountryPreset(id="DE", name_tr="Almanya", name_en="Germany")
    source = OsmCountrySource(MAKINE, de, client=_client(504, [], seen=seen), cache_directory=tmp_path)
    list(source.discover(sleeper=_no_sleep))

    params = dict([r for r in seen if r.url.host.startswith("nominatim")][0].url.params)
    assert params["countrycodes"] == "de"
    assert "viewbox" not in params


def test_nominatim_place_maps_to_overpass_shape():
    element = _to_element({"name": "X", "extratags": {"contact:website": "https://x.com.tr", "email": "a@x.com.tr"}})
    assert element == {"tags": {"name": "X", "website": "https://x.com.tr", "email": "a@x.com.tr"}}
