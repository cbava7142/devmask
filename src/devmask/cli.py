"""Command-line entry point for DevMask."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import time
from typing import Sequence

import uvicorn

from devmask.identity_gen import AGE_GROUPS, COUNTRIES, GENDERS, generate_identities
from devmask.mail_client import MailClient, MailServiceError, Mailbox

logger = logging.getLogger("devmask")


async def _watch_mail(interval: float) -> None:
    client = MailClient()
    try:
        mailbox = await client.new_mailbox()
    except MailServiceError as exc:
        raise SystemExit(f"Could not create a temporary mailbox: {exc}") from exc
    print(f"Temporary address: {mailbox.address} ({mailbox.provider})")
    print("Waiting for messages; press Ctrl+C to stop.")
    seen: set[str] = set()
    while True:
        try:
            messages = await client.inbox(mailbox)
            for message in reversed(messages):
                if message.id in seen:
                    continue
                seen.add(message.id)
                print(f"\n{message.timestamp}  {message.sender} — {message.subject}")
                if message.otp_code:
                    print(f"Verification code: {message.otp_code}")
                if message.snippet:
                    print(message.snippet)
        except MailServiceError as exc:
            logger.warning("Could not refresh inbox: %s", exc)
        await asyncio.sleep(interval)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="devmask", description="Local-first QA identity and disposable mail tools.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    mail_parser = subparsers.add_parser("mail", help="Create a temporary email and poll for messages")
    mail_parser.add_argument("--interval", type=float, default=5.0, help="Poll interval in seconds (default: 5)")

    identity_parser = subparsers.add_parser("identity", help="Generate offline synthetic QA identities")
    identity_parser.add_argument("--country", choices=[country.code for country in COUNTRIES], default="US")
    identity_parser.add_argument("--gender", choices=GENDERS, default="any")
    identity_parser.add_argument("--age-group", choices=AGE_GROUPS, default="any")
    identity_parser.add_argument("--count", type=int, default=1)
    identity_parser.add_argument("--json", action="store_true", help="Print JSON (the default output format)")

    serve_parser = subparsers.add_parser("serve", help="Run the local DevMask web application")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8765)
    serve_parser.add_argument("--reload", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "mail":
        if args.interval <= 0:
            parser.error("--interval must be greater than zero")
        try:
            asyncio.run(_watch_mail(args.interval))
        except KeyboardInterrupt:
            print("\nStopped.")
    elif args.command == "identity":
        try:
            identities = generate_identities(
                args.country,
                args.count,
                gender=args.gender,
                age_group=args.age_group,
            )
        except ValueError as exc:
            parser.error(str(exc))
        print(json.dumps(identities[0] if args.count == 1 else identities, indent=2))
    elif args.command == "serve":
        uvicorn.run("devmask.server:app", host=args.host, port=args.port, reload=args.reload)


if __name__ == "__main__":
    main()
