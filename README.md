# SupportDesk

A self-hosted customer support workspace for small teams. Keep tickets, customer context, replies, and internal notes together, with a customer portal that works without an email provider.


![Application interface with optional fictional demonstration data](docs/inbox.jpg)

## What works

- Workspace registration, sign-in, hashed passwords, and session authentication.
- Tenant-isolated customer and ticket records in SQLite.
- Searchable inbox with open, waiting, resolved, mine, and unassigned views.
- Ticket assignment, priorities, status changes, and an activity timeline.
- Public customer intake and private per-ticket conversation links.
- Customer replies that reopen resolved tickets; internal notes stay private.
- Single-use, 48-hour agent invitation links and owner-only workspace settings.
- Reports computed from actual ticket records: workload, priority, incoming volume, resolution time.
- Responsive desktop, tablet, and phone interfaces.

## Run locally

Python 3.11+ is required. No Node build step or external database is needed.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5057** and create a workspace. Data and the local session secret persist in the ignored `instance/` directory. New workspaces are empty.

## Optional demonstration data

```sh
python seed_demo.py
DEMO_MODE=1 python app.py
```

Visit **http://127.0.0.1:5057/demo**. This explicitly enabled route signs into the fictional **Northstar · Demo** workspace with ten tickets and three agents. Do not enable `DEMO_MODE` on a public deployment. Demo accounts have random passwords; use the demo route locally or create your own account.

## Docker

```sh
docker compose up --build
```

The app listens on localhost port 5057 and stores data in the `supportdesk-data` named volume. The container runs as a non-root user under Gunicorn. Put a TLS reverse proxy in front for remote access and set `COOKIE_SECURE=1` for HTTPS. For a non-Docker deployment:

```sh
COOKIE_SECURE=1 gunicorn --bind 127.0.0.1:5057 --workers 1 --threads 4 app:app
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `5057` | Local development server port |
| `SUPPORTDESK_DATA` | `./instance` | Database and persistent local secret directory |
| `SECRET_KEY` | Generated and persisted locally | Optional externally managed session secret |
| `COOKIE_SECURE` | `0` | Set `1` when served through HTTPS |
| `DEMO_MODE` | `0` | Enables local demo login only when `1` |

## Tests

```sh
python -m unittest discover -s tests -v
```

The integration suite covers authentication, CSRF, tenant isolation, private-note visibility, ticket lifecycle, public intake, invitation reuse, owner permissions, validation, transaction rollback, rate limiting, and security headers. GitHub Actions runs the suite on Python 3.11 and 3.13.

## Architecture

`app.py` contains the Flask JSON API and SQLite schema. `static/app.js` renders the authenticated workspace; `static/portal.js` handles customer intake and conversation pages. CSS and IBM Plex Sans are served locally. Browser requests are same-origin and use CSRF-protected session cookies. SQL queries are parameterized, and browser output escapes customer content.

The application deliberately has no email delivery: “Post reply” saves a reply in the customer's portal. Share the conversation link separately. No email or invitation is sent automatically.

## Scope and deployment limits

This is a working MVP, not a claim of production certification. It does not include billing, SSO, email verification, password recovery, attachments, real-time updates, account deletion, or member removal. Accounts belong to one workspace. The first API version loads the workspace's complete ticket list, so use it for small teams rather than large support centers.

Private conversation links are bearer credentials: anyone holding a link can read and reply to that ticket. Customer email addresses entered into the public form are unverified. Use verified email authentication and revocable customer sessions before handling sensitive customer information. Internal notes and ticket-management controls remain behind agent authentication. Invite links are also bearer credentials and should be shared directly with intended teammates.

Rate limiting is a lightweight SQLite implementation using the direct client address; it does not trust proxy headers. A public deployment should also enforce request limits at its trusted reverse proxy. SQLite requires a persistent local disk; back up the database using SQLite's backup API and protect backups and the session secret. There is no versioned schema migration framework yet.

## History

SupportDesk was implemented on **November 27, 2026**. Its actual implementation commits use that date. The repository also retains synthetic calendar commits from an earlier contribution-calendar experiment. Those backdated entries do not represent development of SupportDesk in prior years.

## Typography

IBM Plex Sans is bundled under the SIL Open Font License; see `static/FONT-LICENSE.txt`. Design choices and demo-data scope are recorded in [docs/design.md](docs/design.md).
