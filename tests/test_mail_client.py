import asyncio

import pytest

from devmask.mail_client import MailClient, MailServiceError, Mailbox, extract_otp


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Your verification code is 1234.", "1234"),
        ("Use 76543210 to continue", "76543210"),
        ("Order 123 has no verification code", None),
        ("123456789 is too long", None),
    ],
)
def test_extracts_only_four_to_eight_digit_codes(text: str, expected: str | None) -> None:
    assert extract_otp(text) == expected


def test_new_mailbox_falls_back_when_mail_tm_is_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    client = MailClient()
    expected = Mailbox("qa@1secmail.test", "1secmail")

    async def unavailable() -> Mailbox:
        raise MailServiceError("offline")

    async def fallback() -> Mailbox:
        return expected

    monkeypatch.setattr(client, "_new_mail_tm_mailbox", unavailable)
    monkeypatch.setattr(client, "_new_1secmail_mailbox", fallback)
    assert asyncio.run(client.new_mailbox()) == expected


def test_reports_when_both_providers_are_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    client = MailClient()

    async def unavailable() -> Mailbox:
        raise MailServiceError("offline")

    monkeypatch.setattr(client, "_new_mail_tm_mailbox", unavailable)
    monkeypatch.setattr(client, "_new_1secmail_mailbox", unavailable)
    with pytest.raises(MailServiceError, match="Mail providers are unavailable"):
        asyncio.run(client.new_mailbox())
