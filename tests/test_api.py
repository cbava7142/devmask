from fastapi.testclient import TestClient

from devmask import __version__
from devmask.mail_client import MailMessage, MailServiceError, Mailbox
from devmask.server import create_app


class FakeMailClient:
    async def new_mailbox(self) -> Mailbox:
        return Mailbox("qa@example.test", "mail.tm", "fake-token")

    async def inbox(self, mailbox: Mailbox) -> list[MailMessage]:
        return [
            MailMessage(
                id="msg-1",
                sender="qa@example.test",
                subject="Your code is 123456",
                snippet="Your verification code is 123456",
                timestamp="2026-01-01T10:00:00+00:00",
                unread=True,
                otp_code="123456",
            )
        ]

    async def message(self, mailbox: Mailbox, message_id: str) -> MailMessage:
        return MailMessage(
            id=message_id,
            sender="qa@example.test",
            subject="Verification",
            snippet="Code 123456",
            timestamp="2026-01-01T10:00:00+00:00",
            unread=True,
            otp_code="123456",
            text="Your code is 123456",
            html="<p>Your code is 123456</p>",
        )


def test_health_and_ui_routes() -> None:
    app = create_app(FakeMailClient())
    client = TestClient(app)
    assert app.version == __version__ == "1.0.2"
    assert client.get("/api/health").json() == {"status": "ok", "name": "DevMask"}
    html = client.get("/").text
    assert "Temporary inbox" in html
    assert 'id="countrySelect"' in html
    assert 'id="genderSelect"' in html
    assert 'id="ageGroupSelect"' in html
    assert 'id="privacy-policy"' in html
    assert '<symbol id="icon-copy"' in html
    assert client.get("/assets/devmask.svg").status_code == 200


def test_mail_routes_require_address_then_return_messages() -> None:
    client = TestClient(create_app(FakeMailClient()))
    assert client.get("/api/mail/inbox").status_code == 409
    created = client.post("/api/mail/new")
    assert created.json() == {"address": "qa@example.test", "provider": "mail.tm"}
    inbox = client.get("/api/mail/inbox")
    assert inbox.status_code == 200
    assert inbox.json()["messages"][0]["otp_code"] == "123456"
    message = client.get("/api/mail/message/msg-1")
    assert message.json()["html"] == "<p>Your code is 123456</p>"


def test_identity_api_returns_country_options_and_validates_profiles() -> None:
    client = TestClient(create_app(FakeMailClient()))
    countries = client.get("/api/identity/countries").json()["countries"]
    assert len(countries) >= 25
    assert any(item["name"] == "Pakistan" and item["flag"] == "🇵🇰" for item in countries)
    generated = client.post(
        "/api/identity/generate",
        json={"country": "GB", "count": 2, "gender": "female", "age_group": "25-34"},
    )
    assert generated.status_code == 200
    assert len(generated.json()["identities"]) == 2
    assert all(item["gender"] == "female" and 25 <= item["age"] <= 34 for item in generated.json()["identities"])
    assert client.post("/api/identity/generate", json={"country": "XX"}).status_code == 422
    assert client.post("/api/identity/generate", json={"country": "US", "gender": "other"}).status_code == 422
    assert client.post("/api/identity/generate", json={"country": "US", "age_group": "12-17"}).status_code == 422
    assert client.post("/api/identity/generate", json={"count": 26}).status_code == 422


def test_mail_provider_errors_are_returned_as_service_unavailable() -> None:
    class OfflineMailClient(FakeMailClient):
        async def new_mailbox(self) -> Mailbox:
            raise MailServiceError("offline")

    response = TestClient(create_app(OfflineMailClient())).post("/api/mail/new")
    assert response.status_code == 503
    assert "offline" in response.json()["detail"]
