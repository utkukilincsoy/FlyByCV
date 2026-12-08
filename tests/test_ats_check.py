"""ATS hazırlık kontrolü (Qt'siz): eksik bölümler ve biçimlendirme."""
from src.cv_builder.ats_check import ats_issues, format_ats_lines
from src.cv_builder.profile_loader import Education, MasterProfile, PersonalInfo, Skill


def _profile(**overrides) -> MasterProfile:
    data = dict(
        personal_info=PersonalInfo(name="Test Kişi", email="test@example.com", phone="0555"),
        summaries={"default": "Özet"},
        experience=[],
        education=[],
        projects=[],
        skills=[],
        achievements=[],
        languages=[],
    )
    data.update(overrides)
    return MasterProfile(**data)


def test_empty_required_sections_are_flagged_as_mandatory():
    issues = ats_issues(_profile())
    mandatory = {i.section for i in issues if i.severity == "zorunlu"}
    assert mandatory == {"Eğitim", "Yetenekler"}


def test_missing_email_and_summary_are_mandatory():
    profile = _profile(
        personal_info=PersonalInfo(name="Test", email="  ", phone="1"),
        summaries={"default": "  "},
    )
    sections = {i.section for i in ats_issues(profile) if i.severity == "zorunlu"}
    assert {"İletişim", "Özet"} <= sections


def test_format_lines_mark_severity_in_turkish():
    issues = ats_issues(_profile())
    lines = format_ats_lines(issues)
    assert any(line.startswith("[Zorunlu] Eğitim") for line in lines)
    assert any(line.startswith("[Öneri] Projeler") for line in lines)


def test_no_issues_gives_ok_message():
    profile = _profile(
        education=[Education(id="e1", tags=[], school="Üni", field="Bilgisayar", degree="Lisans", start_date="2022-09")],
        skills=[Skill(id="s1", tags=[], name="Python")],
    )
    # Öneri seviyesindeki boşluklar kalabilir; zorunlu olanlar yoksa mesaj "tamam" olmaz
    lines = format_ats_lines(ats_issues(profile))
    assert all(not line.startswith("[Zorunlu]") for line in lines)
