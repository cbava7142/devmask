import csv
import io
import json
import re
from datetime import date

import pytest

from devmask.identity_gen import (
    AGE_GROUPS,
    COUNTRIES,
    COUNTRY_BY_CODE,
    GENDERS,
    _REGIONAL_NAMES,
    country_options,
    generate_identities,
    generate_identity,
    export_csv,
    export_json,
)


def _is_luhn_valid(number: str) -> bool:
    digits = [int(digit) for digit in number]
    checksum = sum(
        (digit * 2 - 9 if digit * 2 > 9 else digit * 2) if index % 2 == 1 else digit
        for index, digit in enumerate(reversed(digits))
    )
    return checksum % 10 == 0


def _actual_age(dob: date, today: date | None = None) -> int:
    today = today or date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def test_country_selector_contains_all_requested_flags_and_names() -> None:
    options = country_options()
    assert len(options) >= 25
    assert len({country["code"] for country in options}) == len(options)
    assert {country["code"] for country in options} == {country.code for country in COUNTRIES}
    for country in COUNTRIES:
        assert country.flag
        assert country.name
    assert COUNTRY_BY_CODE["PK"].flag == "🇵🇰"
    assert COUNTRY_BY_CODE["PK"].name == "Pakistan"
    assert COUNTRY_BY_CODE["US"].name == "United States"


@pytest.mark.parametrize("country", [country.code for country in COUNTRIES])
def test_generates_country_specific_profile_and_phone(country: str) -> None:
    profile = generate_identity(country)
    assert profile["country_code"] == country
    assert profile["country"] == COUNTRY_BY_CODE[country].name
    assert profile["country_flag"] == COUNTRY_BY_CODE[country].flag
    assert profile["phone"].startswith(COUNTRY_BY_CODE[country].phone_prefix)
    assert len(profile["uuid"]) == 36
    assert profile["qa_test_card"].startswith("400000")
    assert _is_luhn_valid(profile["qa_test_card"])
    assert profile["address"]
    assert profile["city_postal"]
    assert "\n" not in profile["address"]
    dob = date.fromisoformat(profile["date_of_birth"])
    assert profile["age"] == _actual_age(dob)


@pytest.mark.parametrize("gender", GENDERS)
def test_gender_selection_is_applied_and_names_are_gendered(gender: str) -> None:
    profile = generate_identity("PK", gender=gender)
    assert profile["gender"] in {"male", "female"}
    if gender != "any":
        assert profile["gender"] == gender
    first_name = profile["full_name"].split()[0]
    assert first_name in _REGIONAL_NAMES["PK"][0 if profile["gender"] == "male" else 1]


@pytest.mark.parametrize(
    ("age_group", "minimum", "maximum"),
    [
        ("18-24", 18, 24),
        ("25-34", 25, 34),
        ("35-44", 35, 44),
        ("45-54", 45, 54),
        ("55+", 55, 80),
        ("any", 18, 80),
    ],
)
def test_age_and_date_of_birth_match_selected_group(age_group: str, minimum: int, maximum: int) -> None:
    profile = generate_identity("US", age_group=age_group)
    actual_age = _actual_age(date.fromisoformat(profile["date_of_birth"]))
    assert profile["age"] == actual_age
    assert minimum <= actual_age <= maximum


def test_country_phone_numbers_follow_required_formats() -> None:
    assert re.fullmatch(r"\+92 3\d{2} \d{7}", generate_identity("PK")["phone"])
    assert re.fullmatch(r"\+1 \(\d{3}\) \d{3}-\d{4}", generate_identity("US")["phone"])
    assert re.fullmatch(r"\+44 7\d{3} \d{6}", generate_identity("GB")["phone"])


def test_bulk_generation_and_export_formats() -> None:
    profiles = generate_identities("GB", 3, gender="female", age_group="25-34")
    assert len(profiles) == 3
    assert len(json.loads(export_json(profiles))) == 3
    rows = list(csv.DictReader(io.StringIO(export_csv(profiles))))
    assert len(rows) == 3
    assert "qa_test_card" in rows[0]
    assert all(profile["gender"] == "female" for profile in profiles)
    assert all(25 <= profile["age"] <= 34 for profile in profiles)


@pytest.mark.parametrize("count", [0, 26])
def test_bulk_count_is_limited(count: int) -> None:
    with pytest.raises(ValueError, match="between 1 and 25"):
        generate_identities(count=count)


def test_unknown_country_gender_and_age_group_are_rejected() -> None:
    with pytest.raises(ValueError, match="Unsupported country"):
        generate_identity("XX")
    with pytest.raises(ValueError, match="Unsupported gender"):
        generate_identity("US", gender="other")
    with pytest.raises(ValueError, match="Unsupported age group"):
        generate_identity("US", age_group="12-17")
