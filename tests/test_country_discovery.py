"""Yurt dışı ülke keşfi: ülke sorgusu, kimlik çakışmazlığı ve kaynak seçimi (ağ yok)."""
from src.company_finder.osm_source import OsmCountrySource, build_country_query, build_query
from src.core.countries import CountryPreset, load_countries
from src.core.professions import load_profession_presets

MAKINE = load_profession_presets()["makine_muhendisligi"]


def test_country_query_uses_iso_area_not_bbox():
    query = build_country_query(["office=engineer"], "DE")
    assert 'area["ISO3166-1"="DE"][admin_level=2]->.searchArea;' in query
    assert '(area.searchArea)' in query
    assert "bbox" not in query


def test_city_query_is_unchanged_by_country_support():
    bbox = (28.9, 40.8, 29.5, 41.3)
    assert "[out:json]" in build_query(["office=engineer"], bbox)
    assert "area[" not in build_query(["office=engineer"], bbox)


def test_country_source_has_distinct_state_key_from_cities():
    country = CountryPreset(id="DE", name_tr="Almanya", name_en="Germany")
    source = OsmCountrySource(MAKINE, country)
    assert source.state_key == "osm:makine_muhendisligi|country:DE"
    assert source.name == "OpenStreetMap (Almanya)"


def test_countries_preset_loads_with_turkish_and_english_names():
    countries = load_countries()
    assert countries["DE"].name_tr == "Almanya"
    assert countries["NL"].name_en == "Netherlands"


def test_country_checklist_round_trips_selection(qtbot):
    from src.core.countries import load_countries
    from src.ui.settings_data import default_form
    from src.ui.settings_groups.sources_group import SourcesGroup

    group = SourcesGroup(cities={}, profession_presets={})
    qtbot.addWidget(group)
    form = default_form()
    group.set_values(type(form)(**{**form.__dict__, "autopilot_countries": ["DE", "NL"]}))

    assert sorted(group.selected_countries()) == ["DE", "NL"]
    assert set(group.selected_countries()) <= set(load_countries())


def test_unknown_country_code_is_rejected_on_save():
    from src.ui.settings_data import default_form, validate_form

    form = default_form()
    errors = validate_form(type(form)(**{**form.__dict__, "autopilot_countries": ["XX"]}))
    assert any("Bilinmeyen ülke kodu" in e for e in errors)


def test_selected_countries_become_discovery_sources_without_a_city(session):
    from src.autopilot import runner
    from src.core.settings import KEY_AUTOPILOT_COUNTRIES, KEY_PROFESSION, KEY_USE_OSM, set_setting

    set_setting(session, KEY_PROFESSION, "makine_muhendisligi")
    set_setting(session, KEY_USE_OSM, True)
    set_setting(session, KEY_AUTOPILOT_COUNTRIES, ["DE", "NL"])
    session.commit()

    sources = runner.resolve_discovery_sources(session)

    keys = {s.state_key for s in sources if isinstance(s, OsmCountrySource)}
    assert keys == {"osm:makine_muhendisligi|country:DE", "osm:makine_muhendisligi|country:NL"}
    assert not any(getattr(s, "_city", None) is not None and s.name.startswith("OpenStreetMap (Ankara") for s in sources)


def test_countries_are_ignored_when_osm_is_off(session):
    from src.autopilot import runner
    from src.core.settings import KEY_AUTOPILOT_COUNTRIES, KEY_PROFESSION, KEY_USE_OSM, set_setting

    set_setting(session, KEY_PROFESSION, "makine_muhendisligi")
    set_setting(session, KEY_USE_OSM, False)
    set_setting(session, KEY_AUTOPILOT_COUNTRIES, ["DE"])
    session.commit()

    assert not any(isinstance(s, OsmCountrySource) for s in runner.resolve_discovery_sources(session))


def test_name_exclusion_drops_software_firms_from_machinery_search(tmp_path):
    from src.company_finder.osm_source import OsmSource
    from src.core.cities import CityPreset

    city = CityPreset(id="06", name_tr="Ankara", iso_code="TR-06", bbox=(32.4, 39.7, 33.2, 40.2), center=(32.85, 39.93))
    elements = [
        {"tags": {"name": "Yılmaz Makine İmalat", "website": "https://makine-yilmaz.com.tr"}},
        {"tags": {"name": "Atlas Yazılım Ltd", "website": "https://atlas-yazilim.com.tr"}},
    ]
    source = OsmSource(MAKINE, city, cache_directory=tmp_path)
    source._load_elements = lambda sleeper: elements  # ağ yok

    names = [lead.name for lead in source.discover(sleeper=lambda _s: None)]

    assert "Yılmaz Makine İmalat" in names
    assert "Atlas Yazılım Ltd" not in names


def test_engineering_presets_exclude_software_firms_but_electronics_and_software_do_not():
    presets = load_profession_presets()
    for pid in ("makine_muhendisligi", "endustri_muhendisligi", "insaat_muhendisligi", "kimya_gida_muhendisligi"):
        assert "yazılım" in presets[pid].osm_name_exclude, pid
    # Elektrik-elektronik ve yazılım, teknoloji firmalarına gerçekten uyar: dışlanmaz.
    assert presets["elektrik_elektronik_muhendisligi"].osm_name_exclude == []
    assert presets["yazilim"].osm_name_exclude == []


def test_country_companies_are_marked_listing_only_and_never_sent(session, pdf_path):
    from src.company_finder.osm_source import SOURCE_OSM_COUNTRY
    from src.core.models import STATUS_QUEUED
    from src.sender.smtp_sender import FOREIGN_SENDING_BLOCKED_REASON, send_application
    from tests.conftest import build_application_row, build_sample_profile

    country = CountryPreset(id="DE", name_tr="Almanya", name_en="Germany")
    assert OsmCountrySource(MAKINE, country).company_source == SOURCE_OSM_COUNTRY

    app, _ = build_application_row(
        session, domain="berlin-makina.de", cv_pdf_path=pdf_path, status=STATUS_QUEUED,
        company_overrides={"source": SOURCE_OSM_COUNTRY},
    )
    session.commit()

    sent_calls = []

    def transport(*args, **kwargs):  # hiçbir mail gitmemeli
        sent_calls.append(args)
        raise AssertionError("yurt dışı firmaya taşıyıcı çağrıldı")

    result = send_application(session, app, build_sample_profile(), auto_mode=False, transport=transport)

    assert sent_calls == []
    assert result.sent is False
    assert result.refused_reason == FOREIGN_SENDING_BLOCKED_REASON


def test_city_queue_orders_sources_first_city_then_queue_and_teknokent_once(session):
    from src.autopilot import runner
    from src.company_finder.osm_source import OsmSource
    from src.company_finder.teknokent_source import TEKNOKENT_SOURCES
    from src.core.settings import KEY_AUTOPILOT_CITY, KEY_AUTOPILOT_CITY_QUEUE, KEY_PROFESSION, KEY_USE_OSM, set_setting

    set_setting(session, KEY_PROFESSION, "yazilim")
    set_setting(session, KEY_USE_OSM, True)
    set_setting(session, KEY_AUTOPILOT_CITY, "06")
    set_setting(session, KEY_AUTOPILOT_CITY_QUEUE, ["26"])
    session.commit()

    sources = runner.resolve_discovery_sources(session)

    osm_keys = [s.state_key for s in sources if isinstance(s, OsmSource)]
    assert osm_keys == ["osm:yazilim|06", "osm:yazilim|26"]  # ilk şehir önce
    teknokent_positions = [i for i, s in enumerate(sources) if s in TEKNOKENT_SOURCES]
    assert len(teknokent_positions) == len(TEKNOKENT_SOURCES)  # bir kez eklendi
    assert teknokent_positions == list(range(len(TEKNOKENT_SOURCES)))  # ilk şehirle birlikte başta


def test_city_queue_box_parses_codes_and_round_trips(qtbot):
    from src.ui.settings_data import default_form
    from src.ui.settings_groups.sources_group import SourcesGroup

    group = SourcesGroup(cities={}, profession_presets={})
    qtbot.addWidget(group)
    group.city_queue_edit.setText("26, 6 ;35,,")
    assert group.city_queue() == ["26", "06", "35"]

    form = default_form()
    group.set_values(type(form)(**{**form.__dict__, "autopilot_city_queue": ["26", "35"]}))
    assert group.city_queue_edit.text() == "26, 35"


def test_city_queue_validation_rejects_unknown_duplicate_and_first_city():
    from src.ui.settings_data import default_form, validate_form

    base = default_form()
    form = type(base)(**{**base.__dict__, "autopilot_city": "06", "autopilot_city_queue": ["99", "26", "26", "06"]})
    errors = validate_form(form)
    assert any("Bilinmeyen şehir kodu (sıra)" in e for e in errors)
    assert any("birden fazla" in e for e in errors)
    assert any("İlk şehir sıranın içinde" in e for e in errors)


def test_psychology_and_dentistry_packs_search_by_their_osm_tags():
    presets = load_profession_presets()
    assert presets["psikoloji"].osm_tags == ["healthcare=psychotherapist", "healthcare=counselling"]
    assert presets["dis_hekimligi"].osm_tags == ["healthcare=dentist"]
    assert not presets["psikoloji"].technical and not presets["dis_hekimligi"].technical
