"""Meslek dışı firma adayları: yalnızca okur, hiçbir kaydı değiştirmez."""
from src.company_finder.mismatch_report import find_mismatch_candidates
from src.core.models import Company


def _add(session, name, domain):
    session.add(Company(name=name, domain=domain, source="osm"))
    session.commit()


def test_finds_companies_whose_names_contain_excluded_words(session):
    _add(session, "Atlas Yazılım Ltd", "atlas.com.tr")
    _add(session, "Yılmaz Makine", "yilmaz.com.tr")

    found = find_mismatch_candidates(session, ["yazılım", "bilişim"])

    assert [c.name for c in found] == ["Atlas Yazılım Ltd"]
    assert found[0].matched_word == "yazılım"


def test_is_case_insensitive(session):
    _add(session, "NEXT SOFTWARE A.Ş.", "next.com.tr")
    assert len(find_mismatch_candidates(session, ["software"])) == 1


def test_nothing_is_deleted_or_changed(session):
    _add(session, "Atlas Yazılım Ltd", "atlas.com.tr")
    find_mismatch_candidates(session, ["yazılım"])
    from sqlmodel import select

    assert session.exec(select(Company)).all()


def test_empty_word_list_returns_nothing(session):
    _add(session, "Atlas Yazılım Ltd", "atlas.com.tr")
    assert find_mismatch_candidates(session, []) == []
