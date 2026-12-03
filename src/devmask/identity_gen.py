"""Offline synthetic identity generation for software QA."""

from __future__ import annotations

import csv
import io
import json
import random
import uuid
from datetime import date
from typing import Any

from faker import Faker

SUPPORTED_LOCALES = ("en_US", "en_GB", "de_DE", "en_PK", "en_IN", "fr_FR", "ja_JP")


def _luhn_check_digit(partial_number: str) -> str:
    digits = [int(digit) for digit in partial_number]
    checksum = 0
    for index, digit in enumerate(reversed(digits)):
        if index % 2 == 0:
            doubled = digit * 2
            checksum += doubled - 9 if doubled > 9 else doubled
        else:
            checksum += digit
    return str((-checksum) % 10)


def _qa_test_card(rng: random.Random) -> str:
    # 400000 is a commonly reserved test prefix, not a payment credential.
    partial = "400000" + "".join(str(rng.randrange(10)) for _ in range(9))
    return partial + _luhn_check_digit(partial)


def generate_identity(locale: str = "en_US", *, rng: random.Random | None = None) -> dict[str, Any]:
    """Generate one synthetic profile without making network requests."""
    if locale not in SUPPORTED_LOCALES:
        raise ValueError(f"Unsupported locale {locale!r}. Choose from: {', '.join(SUPPORTED_LOCALES)}")

    faker = Faker(locale)
    if rng is not None:
        faker.seed_instance(rng.randrange(0, 2**32))
    dob: date = faker.date_of_birth(minimum_age=18, maximum_age=80)
    full_name = faker.name()
    return {
        "full_name": full_name,
        "username": faker.user_name(),
        "password": faker.password(length=16, special_chars=True, digits=True, upper_case=True, lower_case=True),
        "date_of_birth": dob.isoformat(),
        "address": faker.address().replace("\n", ", "),
        "phone": faker.phone_number(),
        "company": faker.company(),
        "job_title": faker.job(),
        "uuid": str(uuid.uuid4()),
        "ipv4": faker.ipv4_private(),
        "qa_test_card": _qa_test_card(rng or random.SystemRandom()),
    }


def generate_identities(locale: str = "en_US", count: int = 1) -> list[dict[str, Any]]:
    if not 1 <= count <= 25:
        raise ValueError("count must be between 1 and 25")
    return [generate_identity(locale) for _ in range(count)]


def export_json(identities: list[dict[str, Any]]) -> str:
    return json.dumps(identities, ensure_ascii=False, indent=2)


def export_csv(identities: list[dict[str, Any]]) -> str:
    if not identities:
        return ""
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(identities[0]))
    writer.writeheader()
    writer.writerows(identities)
    return output.getvalue()
