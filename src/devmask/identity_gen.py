"""Offline synthetic identity generation for software QA."""

from __future__ import annotations

import csv
import io
import json
import random
import secrets
import uuid
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any

from faker import Faker


@dataclass(frozen=True)
class Country:
    code: str
    name: str
    flag: str
    locale: str
    phone_prefix: str


COUNTRIES = (
    Country("PK", "Pakistan", "🇵🇰", "en_PK", "+92"),
    Country("US", "United States", "🇺🇸", "en_US", "+1"),
    Country("GB", "United Kingdom", "🇬🇧", "en_GB", "+44"),
    Country("AE", "United Arab Emirates", "🇦🇪", "ar_AE", "+971"),
    Country("SA", "Saudi Arabia", "🇸🇦", "ar_SA", "+966"),
    Country("IN", "India", "🇮🇳", "en_IN", "+91"),
    Country("CA", "Canada", "🇨🇦", "en_CA", "+1"),
    Country("AU", "Australia", "🇦🇺", "en_AU", "+61"),
    Country("DE", "Germany", "🇩🇪", "de_DE", "+49"),
    Country("FR", "France", "🇫🇷", "fr_FR", "+33"),
    Country("IT", "Italy", "🇮🇹", "it_IT", "+39"),
    Country("ES", "Spain", "🇪🇸", "es_ES", "+34"),
    Country("NL", "Netherlands", "🇳🇱", "nl_NL", "+31"),
    Country("SE", "Sweden", "🇸🇪", "sv_SE", "+46"),
    Country("CH", "Switzerland", "🇨🇭", "de_CH", "+41"),
    Country("TR", "Turkey", "🇹🇷", "tr_TR", "+90"),
    Country("JP", "Japan", "🇯🇵", "ja_JP", "+81"),
    Country("KR", "South Korea", "🇰🇷", "ko_KR", "+82"),
    Country("SG", "Singapore", "🇸🇬", "en_US", "+65"),
    Country("MY", "Malaysia", "🇲🇾", "en_US", "+60"),
    Country("BR", "Brazil", "🇧🇷", "pt_BR", "+55"),
    Country("MX", "Mexico", "🇲🇽", "es_MX", "+52"),
    Country("ZA", "South Africa", "🇿🇦", "en_GB", "+27"),
    Country("EG", "Egypt", "🇪🇬", "ar_EG", "+20"),
    Country("NG", "Nigeria", "🇳🇬", "en_NG", "+234"),
)
COUNTRY_BY_CODE = {country.code: country for country in COUNTRIES}
SUPPORTED_COUNTRIES = tuple(COUNTRY_BY_CODE)
GENDERS = ("any", "male", "female")
AGE_GROUPS = ("18-24", "25-34", "35-44", "45-54", "55+", "any")

_REGIONAL_NAMES: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "PK": (
        ("Aariz", "Adeel", "Daniyal", "Farhan", "Haris", "Hamza", "Ibrahim", "Mikaal", "Rayan", "Zain"),
        ("Aaliyah", "Aiza", "Amna", "Eman", "Hania", "Inaya", "Mahnoor", "Mariam", "Sana", "Zoya"),
        ("Ahmed", "Butt", "Hussain", "Iqbal", "Khan", "Malik", "Qureshi", "Raza", "Shah", "Siddiqui"),
    ),
    "AE": (
        ("Abdullah", "Ahmed", "Hamdan", "Hamad", "Khalid", "Majid", "Mansoor", "Mohammed", "Rashid", "Zayed"),
        ("Aisha", "Amna", "Fatima", "Hessa", "Latifa", "Mariam", "Mouza", "Noora", "Salama", "Sheikha"),
        ("Al Falasi", "Al Mansoori", "Al Mazrouei", "Al Mehairi", "Al Nuaimi", "Al Qasimi", "Al Suwaidi"),
    ),
    "SA": (
        ("Abdullah", "Abdulaziz", "Faisal", "Fahad", "Khalid", "Majed", "Mohammed", "Omar", "Saud", "Yousef"),
        ("Abeer", "Aisha", "Amal", "Dana", "Deema", "Hala", "Layan", "Noura", "Reem", "Sara"),
        ("Alharbi", "Alqahtani", "Alshammari", "Alzahrani", "Alghamdi", "Alotaibi", "Almutairi"),
    ),
    "IN": (
        ("Aarav", "Aditya", "Arjun", "Dev", "Ishaan", "Kabir", "Neel", "Rohan", "Vihaan", "Vivaan"),
        ("Aadhya", "Ananya", "Diya", "Ira", "Kavya", "Meera", "Priya", "Saanvi", "Tara", "Zara"),
        ("Agarwal", "Chatterjee", "Iyer", "Kapoor", "Mehta", "Patel", "Reddy", "Sharma", "Singh", "Verma"),
    ),
    "SG": (
        ("Aiman", "Ethan", "Harith", "Jia Wei", "Jun Wei", "Kai", "Muhammad", "Ravi", "Wei Ming", "Zhi Hao"),
        ("Aisha", "Alyssa", "Amira", "Hui Min", "Jia Xin", "Mei Lin", "Nur", "Priya", "Siti", "Zara"),
        ("Abdullah", "Chen", "Lim", "Mohamed", "Ng", "Raj", "Tan", "Wong"),
    ),
    "MY": (
        ("Aiman", "Amir", "Daniel", "Hakim", "Haziq", "Irfan", "Muhammad", "Rayyan", "Wei Jian", "Yusuf"),
        ("Aina", "Aisyah", "Amira", "Anis", "Chloe", "Farah", "Nur", "Siti", "Wei Ling", "Zara"),
        ("Abdullah", "Ahmad", "Chan", "Ismail", "Lee", "Lim", "Mohamed", "Tan", "Wong"),
    ),
    "EG": (
        ("Ahmed", "Amr", "Hassan", "Karim", "Mahmoud", "Mohamed", "Mostafa", "Omar", "Tarek", "Youssef"),
        ("Aya", "Farida", "Habiba", "Layla", "Mariam", "Nada", "Nour", "Salma", "Yasmin", "Zeina"),
        ("Abdelrahman", "Ahmed", "El-Sayed", "Farouk", "Hassan", "Ibrahim", "Mahmoud", "Mostafa"),
    ),
}

_PHONE_FORMATS = {
    "PK": lambda r: f"+92 3{r.randrange(10)}{r.randrange(10)} {r.randrange(10**7):07}",
    "US": lambda r: f"+1 ({r.randrange(200, 1000):03}) {r.randrange(200, 1000):03}-{r.randrange(10000):04}",
    "CA": lambda r: f"+1 ({r.randrange(200, 1000):03}) {r.randrange(200, 1000):03}-{r.randrange(10000):04}",
    "GB": lambda r: f"+44 7{r.randrange(1000):03} {r.randrange(1000000):06}",
    "AE": lambda r: f"+971 5{r.choice((0, 2, 4, 5, 6, 8))}{r.randrange(100):02} {r.randrange(1000):03} {r.randrange(10000):04}",
    "SA": lambda r: f"+966 5{r.randrange(10)} {r.randrange(1000):03} {r.randrange(10000):04}",
    "IN": lambda r: f"+91 {r.randrange(6, 10)}{r.randrange(10**9):09}",
    "AU": lambda r: f"+61 4{r.randrange(100):02} {r.randrange(1000):03} {r.randrange(1000):03}",
    "DE": lambda r: f"+49 1{r.randrange(10)} {r.randrange(1000):03} {r.randrange(10000):04}",
    "FR": lambda r: f"+33 {r.choice((6, 7))} {r.randrange(100):02} {r.randrange(100):02} {r.randrange(100):02} {r.randrange(100):02}",
    "IT": lambda r: f"+39 3{r.randrange(10)}{r.randrange(100):02} {r.randrange(1000):03} {r.randrange(10000):04}",
    "ES": lambda r: f"+34 6{r.randrange(10)}{r.randrange(100):02} {r.randrange(1000):03} {r.randrange(1000):03}",
    "NL": lambda r: f"+31 6 {r.randrange(10**8):08}",
    "SE": lambda r: f"+46 7{r.randrange(10)} {r.randrange(100):02} {r.randrange(100):02} {r.randrange(100):02}",
    "CH": lambda r: f"+41 7{r.randrange(10)} {r.randrange(100):02} {r.randrange(100):02} {r.randrange(100):02}",
    "TR": lambda r: f"+90 5{r.randrange(10)}{r.randrange(100):02} {r.randrange(100):03} {r.randrange(100):02} {r.randrange(100):02}",
    "JP": lambda r: f"+81 {r.choice((70, 80, 90))}-{r.randrange(10000):04}-{r.randrange(10000):04}",
    "KR": lambda r: f"+82 10-{r.randrange(10000):04}-{r.randrange(10000):04}",
    "SG": lambda r: f"+65 {r.choice((8, 9))}{r.randrange(10**7):07}",
    "MY": lambda r: f"+60 1{r.choice((0, 1, 2, 3, 4, 6, 7, 8, 9))}-{r.randrange(1000):03} {r.randrange(10000):04}",
    "BR": lambda r: f"+55 ({r.randrange(11, 100):02}) 9{r.randrange(10**4):04}-{r.randrange(10000):04}",
    "MX": lambda r: f"+52 1{r.randrange(10**2):02} {r.randrange(1000):03} {r.randrange(1000):03} {r.randrange(1000):03}",
    "ZA": lambda r: f"+27 {r.choice((6, 7, 8))}{r.randrange(10)} {r.randrange(1000):03} {r.randrange(1000):03}",
    "EG": lambda r: f"+20 {r.choice((10, 11, 12, 15))}{r.randrange(10**8):08}",
    "NG": lambda r: f"+234 {r.choice((70, 80, 81, 90, 91))}{r.randrange(10**8):08}",
}


def country_options() -> list[dict[str, str]]:
    return [asdict(country) for country in COUNTRIES]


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


def _subtract_years(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:
        return day.replace(year=day.year - years, day=28)


def _age_range(age_group: str) -> tuple[int, int]:
    if age_group == "any":
        return 18, 80
    if age_group == "55+":
        return 55, 80
    try:
        minimum, maximum = (int(value) for value in age_group.split("-", 1))
    except (AttributeError, ValueError) as exc:
        raise ValueError(f"Unsupported age group {age_group!r}. Choose from: {', '.join(AGE_GROUPS)}") from exc
    if age_group not in AGE_GROUPS:
        raise ValueError(f"Unsupported age group {age_group!r}. Choose from: {', '.join(AGE_GROUPS)}")
    return minimum, maximum


def _birth_date(age: int, rng: random.Random, today: date | None = None) -> date:
    current = today or date.today()
    latest = _subtract_years(current, age)
    earliest = _subtract_years(current, age + 1) + timedelta(days=1)
    span = (latest - earliest).days
    return earliest + timedelta(days=rng.randrange(span + 1))


def _first_name(faker: Faker, country_code: str, gender: str, rng: random.Random) -> tuple[str, str]:
    regional_names = _REGIONAL_NAMES.get(country_code)
    if regional_names:
        male_names, female_names, surnames = regional_names
        first_name = rng.choice(male_names if gender == "male" else female_names)
        surname = rng.choice(surnames)
    else:
        first_name = faker.first_name_male() if gender == "male" else faker.first_name_female()
        surname = faker.last_name()
    return first_name, surname


def _format_address(faker: Faker, country: Country) -> tuple[str, str]:
    street = faker.street_address().replace("\n", ", ")
    city = faker.city()
    region = (
        faker.state()
        if country.code in {"US", "CA", "AU", "IN", "BR", "MX", "ZA"} and hasattr(faker, "state")
        else ""
    )
    postal_code = faker.postcode()
    city_line = ", ".join(part for part in (city, region, postal_code) if part)
    return street, city_line


def generate_identity(
    country: str = "US",
    *,
    gender: str = "any",
    age_group: str = "any",
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Generate one culturally localized synthetic QA profile offline."""
    if country not in COUNTRY_BY_CODE:
        raise ValueError(f"Unsupported country {country!r}. Choose from: {', '.join(SUPPORTED_COUNTRIES)}")
    if gender not in GENDERS:
        raise ValueError(f"Unsupported gender {gender!r}. Choose from: {', '.join(GENDERS)}")
    minimum_age, maximum_age = _age_range(age_group)

    random_source = rng or random.SystemRandom()
    selected_gender = random_source.choice(("male", "female")) if gender == "any" else gender
    age = random_source.randint(minimum_age, maximum_age)
    country_info = COUNTRY_BY_CODE[country]
    faker = Faker(country_info.locale)
    if rng is not None:
        faker.seed_instance(rng.randrange(0, 2**32))
    first_name, surname = _first_name(faker, country, selected_gender, random_source)
    full_name = f"{first_name} {surname}"
    street_address, city_postal = _format_address(faker, country_info)
    return {
        "full_name": full_name,
        "username": faker.user_name(),
        "password": faker.password(length=16, special_chars=True, digits=True, upper_case=True, lower_case=True),
        "date_of_birth": _birth_date(age, random_source).isoformat(),
        "age": age,
        "gender": selected_gender,
        "country": country_info.name,
        "country_code": country_info.code,
        "country_flag": country_info.flag,
        "address": street_address,
        "city_postal": city_postal,
        "phone": _PHONE_FORMATS[country](random_source),
        "company": faker.company(),
        "job_title": faker.job(),
        "uuid": str(uuid.uuid4()),
        "ipv4": faker.ipv4_private(),
        "qa_test_card": _qa_test_card(random_source),
    }


def generate_identities(
    country: str = "US",
    count: int = 1,
    *,
    gender: str = "any",
    age_group: str = "any",
) -> list[dict[str, Any]]:
    if not 1 <= count <= 25:
        raise ValueError("count must be between 1 and 25")
    return [generate_identity(country, gender=gender, age_group=age_group) for _ in range(count)]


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
