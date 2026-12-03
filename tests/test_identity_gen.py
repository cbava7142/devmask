import csv
import io
import json

import pytest

from devmask.identity_gen import SUPPORTED_LOCALES, export_csv, export_json, generate_identities, generate_identity


def _is_luhn_valid(number: str) -> bool:
    digits = [int(digit) for digit in number]
    checksum = sum(
        (digit * 2 - 9 if digit * 2 > 9 else digit * 2) if index % 2 == 1 else digit
        for index, digit in enumerate(reversed(digits))
    )
    return checksum % 10 == 0


@pytest.mark.parametrize("locale", SUPPORTED_LOCALES)
def test_generates_synthetic_profile_for_each_locale(locale: str) -> None:
    profile = generate_identity(locale)
    assert profile["full_name"]
    assert profile["date_of_birth"]
    assert len(profile["uuid"]) == 36
    assert profile["qa_test_card"].startswith("400000")
    assert _is_luhn_valid(profile["qa_test_card"])


def test_bulk_generation_and_export_formats() -> None:
    profiles = generate_identities("en_US", 3)
    assert len(profiles) == 3
    assert len(json.loads(export_json(profiles))) == 3
    rows = list(csv.DictReader(io.StringIO(export_csv(profiles))))
    assert len(rows) == 3
    assert "qa_test_card" in rows[0]


@pytest.mark.parametrize("count", [0, 26])
def test_bulk_count_is_limited(count: int) -> None:
    with pytest.raises(ValueError, match="between 1 and 25"):
        generate_identities(count=count)


def test_unknown_locale_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unsupported locale"):
        generate_identity("xx_XX")
