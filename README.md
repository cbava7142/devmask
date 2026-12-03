# DevMask

DevMask is a local-first Python 3.12 app for disposable email and offline synthetic QA identities. It includes a FastAPI web interface, a command-line client (`devmask`), and a standalone-browser launcher (`devmask-gui`).

## Install

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

Run the web app at `http://127.0.0.1:8765`:

```bash
devmask serve
```

Or open the desktop-style browser window:

```bash
devmask-gui
```

The launcher uses Chrome, Brave, Chromium, or the system's default browser. The service binds to loopback on a free ephemeral port.

## CLI

```bash
devmask identity --country PK --gender female --age-group 25-34 --count 1 --json
devmask mail
devmask serve --host 127.0.0.1 --port 8765
```

`devmask mail` creates a temporary address and polls every five seconds until stopped with Ctrl+C. Mail uses mail.tm first and falls back to 1secmail. Those are external services; message availability, retention, and privacy are governed by each provider.

Identity profiles are generated offline with Faker for 25 country selections, with optional gender and age-group filters. Bulk generation is limited to 25 profiles. Phone formatting is country-aware; the Luhn-valid card number uses a reserved QA test prefix and is not a payment credential.

## Tests

```bash
python -m pip install -r requirements.txt
pytest
```

The tests do not contact external mail providers.

## Snap

The strict-confinement Snap package is built by `.github/workflows/snap.yml`. Publishing to the Snap Store's `stable` channel is configured for pushes to `main` and requires the `SNAPCRAFT_STORE_CREDENTIALS` repository secret.

## Privacy

DevMask runs locally and does not collect or transmit personal data. Synthetic profiles are generated offline and are not stored by the application. Disposable mail requests are sent to mail.tm or 1secmail, whose independent terms and retention practices apply to addresses and message contents. Never use these inboxes for sensitive correspondence.

Use DevMask only for authorized software QA and test accounts. Generated identities and test payment numbers are synthetic—not real credentials or payment instruments. Do not use them to impersonate anyone, bypass identity checks, conduct transactions, or access services without authorization. For details, open **Export / Settings → Privacy policy & legal notice** in the app.

## License

MIT. See [LICENSE](LICENSE).
