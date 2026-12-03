"""FastAPI application for the DevMask web interface."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from devmask import __version__
from devmask.identity_gen import (
    COUNTRY_BY_CODE,
    country_options,
    generate_identities,
)
from devmask.mail_client import MailClient, MailServiceError, Mailbox

logger = logging.getLogger("devmask")


class IdentityRequest(BaseModel):
    country: str = "US"
    count: int = Field(default=1, ge=1, le=25)
    gender: Literal["any", "male", "female"] = "any"
    age_group: Literal["18-24", "25-34", "35-44", "45-54", "55+", "any"] = "any"


def _static_file() -> Path:
    source_tree_path = Path(__file__).resolve().parents[2] / "static" / "index.html"
    installed_path = Path(sys.prefix) / "share" / "devmask" / "static" / "index.html"
    for candidate in (source_tree_path, installed_path):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("DevMask UI asset static/index.html is missing")


def _asset_dir() -> Path:
    source_tree_path = Path(__file__).resolve().parents[2] / "assets"
    installed_path = Path(sys.prefix) / "share" / "devmask" / "assets"
    for candidate in (source_tree_path, installed_path):
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError("DevMask assets directory is missing")


def create_app(mail_client: MailClient | None = None) -> FastAPI:
    app = FastAPI(title="DevMask", version=__version__)
    app.state.mail_client = mail_client or MailClient()
    app.state.mailbox = None
    app.mount("/assets", StaticFiles(directory=_asset_dir()), name="assets")

    @app.get("/", include_in_schema=False)
    async def home() -> FileResponse:
        try:
            return FileResponse(_static_file(), media_type="text/html")
        except FileNotFoundError as exc:
            logger.exception("Could not locate DevMask UI")
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "name": "DevMask"}

    @app.post("/api/mail/new")
    async def new_mail() -> dict[str, str]:
        try:
            mailbox = await app.state.mail_client.new_mailbox()
        except MailServiceError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        app.state.mailbox = mailbox
        return {"address": mailbox.address, "provider": mailbox.provider}

    @app.get("/api/mail/inbox")
    async def inbox() -> dict[str, Any]:
        mailbox: Mailbox | None = app.state.mailbox
        if mailbox is None:
            raise HTTPException(status_code=409, detail="Create a new address first")
        try:
            messages = await app.state.mail_client.inbox(mailbox)
        except MailServiceError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return {"messages": [message.public_dict() for message in messages]}

    @app.get("/api/mail/message/{message_id}")
    async def message(message_id: str) -> dict[str, Any]:
        mailbox: Mailbox | None = app.state.mailbox
        if mailbox is None:
            raise HTTPException(status_code=409, detail="Create a new address first")
        try:
            result = await app.state.mail_client.message(mailbox, message_id)
        except MailServiceError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return {
            **result.public_dict(),
            "text": result.text,
            "html": result.html,
        }

    @app.post("/api/identity/generate")
    async def identity(request: IdentityRequest) -> dict[str, Any]:
        if request.country not in COUNTRY_BY_CODE:
            raise HTTPException(
                status_code=422,
                detail=f"Unsupported country. Choose from: {', '.join(COUNTRY_BY_CODE)}",
            )
        try:
            identities = generate_identities(
                request.country,
                request.count,
                gender=request.gender,
                age_group=request.age_group,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"country": request.country, "identities": identities}

    @app.get("/api/identity/countries")
    async def countries() -> dict[str, list[dict[str, str]]]:
        return {"countries": country_options()}

    return app


app = create_app()
