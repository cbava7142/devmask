"""Async adapters for mail.tm and 1secmail disposable inboxes."""

from __future__ import annotations

import asyncio
import re
import secrets
import string
from dataclasses import asdict, dataclass
from typing import Any

import httpx

MAIL_TM = "https://api.mail.tm"
ONE_SEC_MAIL = "https://www.1secmail.com/api/v1/"
OTP_PATTERN = re.compile(r"(?<!\d)(\d{4,8})(?!\d)")


class MailServiceError(RuntimeError):
    """A provider is unavailable or returned an unusable response."""


@dataclass(frozen=True)
class Mailbox:
    address: str
    provider: str
    token: str | None = None


@dataclass
class MailMessage:
    id: str
    sender: str
    subject: str
    snippet: str
    timestamp: str
    unread: bool
    otp_code: str | None = None
    text: str = ""
    html: str = ""

    def public_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("html")
        return data


def extract_otp(*parts: str) -> str | None:
    for part in parts:
        match = OTP_PATTERN.search(part or "")
        if match:
            return match.group(1)
    return None


class MailClient:
    """Creates temporary addresses and retrieves their messages."""

    def __init__(self, timeout: float = 12.0) -> None:
        self.timeout = httpx.Timeout(timeout)

    async def _request(
        self,
        method: str,
        url: str,
        *,
        client: httpx.AsyncClient,
        **kwargs: Any,
    ) -> Any:
        try:
            response = await client.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json() if response.content else {}
        except (httpx.HTTPError, ValueError) as exc:
            raise MailServiceError(f"Mail provider request failed: {exc}") from exc

    async def new_mailbox(self) -> Mailbox:
        try:
            return await self._new_mail_tm_mailbox()
        except MailServiceError as primary_error:
            try:
                return await self._new_1secmail_mailbox()
            except MailServiceError as fallback_error:
                raise MailServiceError(
                    f"Mail providers are unavailable. mail.tm: {primary_error}; "
                    f"1secmail: {fallback_error}"
                ) from fallback_error

    async def _new_mail_tm_mailbox(self) -> Mailbox:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            domains = await self._request("GET", f"{MAIL_TM}/domains", client=client)
            if not isinstance(domains, dict):
                raise MailServiceError("mail.tm returned an invalid domain response")
            members = domains.get("hydra:member", [])
            if not isinstance(members, list):
                raise MailServiceError("mail.tm returned an invalid domain list")
            domain = next(
                (
                    item["domain"]
                    for item in members
                    if isinstance(item, dict)
                    and item.get("isActive")
                    and not item.get("isPrivate")
                    and item.get("domain")
                ),
                None,
            )
            if not domain:
                raise MailServiceError("mail.tm returned no active public domains")
            local_part = "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(14))
            address = f"{local_part}@{domain}"
            password = secrets.token_urlsafe(24)
            await self._request(
                "POST",
                f"{MAIL_TM}/accounts",
                client=client,
                json={"address": address, "password": password},
            )
            token_response = await self._request(
                "POST",
                f"{MAIL_TM}/token",
                client=client,
                json={"address": address, "password": password},
            )
            token = token_response.get("token")
            if not token:
                raise MailServiceError("mail.tm did not return an account token")
            return Mailbox(address=address, provider="mail.tm", token=token)

    async def _new_1secmail_mailbox(self) -> Mailbox:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            addresses = await self._request(
                "GET",
                ONE_SEC_MAIL,
                client=client,
                params={"action": "genRandomMailbox", "count": 1},
            )
            if not isinstance(addresses, list) or not addresses or "@" not in addresses[0]:
                raise MailServiceError("1secmail returned no usable address")
            return Mailbox(address=addresses[0], provider="1secmail")

    async def inbox(self, mailbox: Mailbox) -> list[MailMessage]:
        if mailbox.provider == "mail.tm":
            return await self._mail_tm_inbox(mailbox)
        if mailbox.provider == "1secmail":
            return await self._one_sec_mail_inbox(mailbox)
        raise MailServiceError(f"Unknown mail provider: {mailbox.provider}")

    async def message(self, mailbox: Mailbox, message_id: str) -> MailMessage:
        if mailbox.provider == "mail.tm":
            return await self._mail_tm_message(mailbox, message_id)
        if mailbox.provider == "1secmail":
            return await self._one_sec_mail_message(mailbox, message_id)
        raise MailServiceError(f"Unknown mail provider: {mailbox.provider}")

    async def _mail_tm_inbox(self, mailbox: Mailbox) -> list[MailMessage]:
        if not mailbox.token:
            raise MailServiceError("The mail.tm mailbox is missing its session token")
        headers = {"Authorization": f"Bearer {mailbox.token}"}
        async with httpx.AsyncClient(timeout=self.timeout, headers=headers) as client:
            response = await self._request("GET", f"{MAIL_TM}/messages", client=client)
            if not isinstance(response, dict):
                raise MailServiceError("mail.tm returned an invalid inbox response")
            members = response.get("hydra:member", [])
            if not isinstance(members, list) or any(not isinstance(item, dict) or not item.get("id") for item in members):
                raise MailServiceError("mail.tm returned an invalid message list")
            details = await asyncio.gather(
                *(self._request("GET", f"{MAIL_TM}/messages/{item['id']}", client=client) for item in members)
            )
        return [self._parse_mail_tm(item) for item in details]

    async def _mail_tm_message(self, mailbox: Mailbox, message_id: str) -> MailMessage:
        if not mailbox.token:
            raise MailServiceError("The mail.tm mailbox is missing its session token")
        async with httpx.AsyncClient(
            timeout=self.timeout, headers={"Authorization": f"Bearer {mailbox.token}"}
        ) as client:
            detail = await self._request("GET", f"{MAIL_TM}/messages/{message_id}", client=client)
        return self._parse_mail_tm(detail)

    async def _one_sec_mail_inbox(self, mailbox: Mailbox) -> list[MailMessage]:
        login, domain = mailbox.address.split("@", 1)
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            members = await self._request(
                "GET",
                ONE_SEC_MAIL,
                client=client,
                params={"action": "getMessages", "login": login, "domain": domain},
            )
            if not isinstance(members, list) or any(not isinstance(item, dict) or "id" not in item for item in members):
                raise MailServiceError("1secmail returned an invalid message list")
            details = await asyncio.gather(
                *(
                    self._request(
                        "GET",
                        ONE_SEC_MAIL,
                        client=client,
                        params={"action": "readMessage", "login": login, "domain": domain, "id": item["id"]},
                    )
                    for item in members
                )
            )
        return [self._parse_one_sec_mail(item) for item in details]

    async def _one_sec_mail_message(self, mailbox: Mailbox, message_id: str) -> MailMessage:
        login, domain = mailbox.address.split("@", 1)
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            detail = await self._request(
                "GET",
                ONE_SEC_MAIL,
                client=client,
                params={
                    "action": "readMessage",
                    "login": login,
                    "domain": domain,
                    "id": message_id,
                },
            )
        return self._parse_one_sec_mail(detail)

    @staticmethod
    def _parse_mail_tm(data: dict[str, Any]) -> MailMessage:
        if not isinstance(data, dict):
            raise MailServiceError("mail.tm returned an invalid message")
        sender = data.get("from", {})
        sender_text = sender.get("address", "") if isinstance(sender, dict) else str(sender)
        text_parts = data.get("text", [])
        text = "\n".join(text_parts) if isinstance(text_parts, list) else str(text_parts or "")
        html_parts = data.get("html", [])
        html = "\n".join(html_parts) if isinstance(html_parts, list) else str(html_parts or "")
        subject = data.get("subject", "(no subject)")
        snippet = data.get("intro") or text[:180]
        return MailMessage(
            id=str(data.get("id", "")),
            sender=sender_text,
            subject=subject,
            snippet=snippet,
            timestamp=data.get("createdAt", ""),
            unread=not data.get("seen", False),
            otp_code=extract_otp(subject, snippet, text),
            text=text,
            html=html,
        )

    @staticmethod
    def _parse_one_sec_mail(data: dict[str, Any]) -> MailMessage:
        if not isinstance(data, dict):
            raise MailServiceError("1secmail returned an invalid message")
        text = str(data.get("textBody", "") or "")
        html = str(data.get("htmlBody", "") or "")
        subject = data.get("subject", "(no subject)")
        snippet = text[:180] or re.sub(r"<[^>]*>", " ", html)[:180]
        return MailMessage(
            id=str(data.get("id", "")),
            sender=str(data.get("from", "")),
            subject=subject,
            snippet=snippet,
            timestamp=data.get("date", ""),
            unread=True,
            otp_code=extract_otp(subject, snippet, text, html),
            text=text,
            html=html,
        )
