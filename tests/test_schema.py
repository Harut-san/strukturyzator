from src.schema import (
    map_skill_to_category,
    normalize_currency,
    normalize_location_text,
    normalize_remote_mode,
    normalize_salary_period,
    normalize_salary_value,
    normalize_seniority_level,
    normalize_skill_name,
)


def test_skill_normalization_and_category_mapping():
    assert normalize_skill_name("python") == "Python"
    assert normalize_skill_name("UnknownTool") == "Other"
    assert map_skill_to_category("Python") == "programming_language"
    assert map_skill_to_category("Other") == "other"


def test_seniority_normalization_fallbacks():
    assert normalize_seniority_level("Sr Data Engineer") == "Senior"
    assert normalize_seniority_level("Head of Data") == "Director"
    assert normalize_seniority_level("") is None


def test_salary_and_location_normalization():
    assert normalize_salary_value("120000") == 120000.0
    assert normalize_salary_value("12,500") == 12500.0
    assert normalize_salary_value("abc") is None
    assert normalize_currency(" pln ") == "PLN"
    assert normalize_currency("") is None
    assert normalize_salary_period("monthly") == "month"
    assert normalize_salary_period("per year") == "year"
    assert normalize_salary_period("n/a") is None
    assert normalize_remote_mode("work from home") == "remote"
    assert normalize_remote_mode("on-site") == "onsite"
    assert normalize_remote_mode(None) == "unknown"
    assert normalize_location_text(" Warsaw ") == "Warsaw"
    assert normalize_location_text("") is None
