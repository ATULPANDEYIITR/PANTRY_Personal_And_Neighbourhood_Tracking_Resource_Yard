# PANTRY | Personal and Neighbourhood Tracking Resource Yard

PANTRY is a Python application for household pantry inventory, stock movements, expiry monitoring, food-waste reporting, receipt imports, and neighbourhood surplus-food sharing.

> Current delivery: a database-backed household API and a responsive browser workspace for inventory, expiry planning, neighbourhood sharing, insights, and audit verification. Third-party receipt OCR, push notifications, and enterprise identity are not included.

## Capabilities

- Persistent SQLite inventory with household-scoped records and versioned schema setup.
- Item registration, categories, storage locations, low-stock thresholds, expiry dates, and unit costs.
- Transactional restock, consumption, waste, and signed stock-adjustment events. Stock cannot become negative.
- Expiry reports, deterministic expiry classification, and first-expiring-first-out helpers.
- Neighbourhood sharing workflow: reserve stock, publish a coarse pickup area, claim a listing, fulfil it into the receiving household's inventory, or withdraw an open/reserved listing.
- CSV and JSON receipt parsing with strict field validation, preview-before-import, and bounded row/file sizes. No OCR provider is configured.
- Household analytics for stock levels, low stock, expiry, consumption, and waste.
- Audit events for inventory and sharing mutations.
- Responsive browser workspace with mobile navigation, light/dark themes, inventory actions, expiry planner, community share management, live analytics, receipt preview/import, CSV export, and audit verification.
- Installable browser app shell with an app manifest and static-asset caching; API responses and credentials are never placed in the service-worker cache.
- JSON HTTP API, bearer-token protection, per-household tokens, request-size limits, static-asset allow-listing, Content Security Policy, and consistent error responses.

## Requirements

- Python 3.10 or newer.
- SQLite (included with supported Python builds).
- Gunicorn is recommended for Linux deployment; the built-in WSGI server is for local development only.

## Local installation

### Windows PowerShell

\`\`\`powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,server]"
$env:PANTRY_DATABASE_PATH = "data/pantry.sqlite3"
pantry-dev
\`\`\`

### Linux / macOS

\`\`\`bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev,server]"
export PANTRY_DATABASE_PATH="data/pantry.sqlite3"
pantry-dev
\`\`\`

The local server listens on \`http://127.0.0.1:8000\`. Check \`GET /health\` before calling the API.

## Authentication and household isolation

Development mode is unauthenticated for local use. Do not expose development mode to an untrusted network.

For production, set either \`PANTRY_HOUSEHOLD_TOKENS\` or \`PANTRY_API_TOKEN\`. Prefer household-scoped tokens:

\`\`\`bash
export PANTRY_ENV=production
export PANTRY_HOUSEHOLD_TOKENS='{"household-001":"replace-with-a-long-random-token"}'
\`\`\`

Send both \`Authorization: Bearer <household-token>\` and \`X-Household-ID: household-001\` on household API requests. The token must map to the exact household ID. A configured \`PANTRY_API_TOKEN\` is a privileged service-wide administrator credential and can access every household. Store production credentials in a secret manager, not in Git.

## API overview

All API routes return JSON. Household routes require \`X-Household-ID\` and, when authentication is configured, a matching bearer token. The public neighbourhood feed is available at \`GET /api/v1/shares\`; it returns only allow-listed listing fields.

| Method | Path | Purpose |
|---|---|---|
| GET | \`/health\` | Public process and database health |
| GET, POST | \`/api/v1/items\` | List or create inventory lots |
| GET | \`/api/v1/items/{item_id}\` | Read an item within the selected household |
| POST | \`/api/v1/items/{item_id}/adjustments\` | Restock, consume, waste, or adjust stock |
| GET | \`/api/v1/expiry?within_days=7\` | Expired and soon-to-expire inventory |
| GET | \`/api/v1/analytics?period_days=30\` | Household inventory and waste metrics |
| GET | \`/api/v1/audit\` | Recent household audit events |
| GET, POST | \`/api/v1/shares\` | Read the public listing projection or create a listing |
| GET | \`/api/v1/shares/claimed\` | List shares reserved by the selected household |
| GET | \`/api/v1/shares/mine\` | List shares created by the selected household |
| POST | \`/api/v1/shares/{id}/claim\` | Reserve an open listing for another household |
| POST | \`/api/v1/shares/{id}/fulfill\` | Transfer the reserved quantity into recipient inventory |
| POST | \`/api/v1/shares/{id}/withdraw\` | Withdraw an open/reserved listing and restore stock to the donor |
| POST | \`/api/v1/receipts/preview\` | Validate CSV/JSON receipt rows without saving |
| POST | \`/api/v1/receipts/import\` | Validate and atomically import receipt rows |

See [API reference](docs/API.md) for request and response examples.

## Example: create an item

\`\`\`bash
curl -X POST http://127.0.0.1:8000/api/v1/items \\
  -H 'Content-Type: application/json' \\
  -H 'X-Household-ID: household-001' \\
  -d '{"name":"Red lentils","category":"Pulses","quantity":2,"unit":"kg","low_stock_threshold":0.5,"expires_on":"2027-03-31","unit_cost":110}'
\`\`\`

When authentication is enabled, add \`-H 'Authorization: Bearer <household-token>'\`.

## Tests and quality checks

\`\`\`bash
python -m pip install -e ".[dev]"
python -m pytest -q
python -m compileall -q src app tests
ruff check --select E4,E7,E9,F src app tests
python scripts/export_runtime_requirements.py --output .runtime-requirements.txt
pip-audit --requirement .runtime-requirements.txt
\`\`\`

The GitHub Actions workflow runs tests on Python 3.10–3.13, compiles the packages, performs lint and audits the application runtime dependency set (not the runner's CI tooling), and builds the Docker image. A passing test suite does not by itself establish production security; review [security](SECURITY.md) and [operations](docs/operations.md).

## Deployment

A non-root Docker image and Compose configuration are provided. Copy \`.env.example\` to \`.env\`, replace the sample token with unique high-entropy household tokens, then follow [the operations guide](docs/operations.md). Compose binds to loopback by default; place a TLS-terminating reverse proxy in front of it.

## Repository structure

\`\`\`text
app/                         Compatibility adapters for domain modules
docs/                        Architecture, API, operations, development
src/pantry_personal.../      Application package
  migrations/                Versioned SQLite schema
  config.py                  Environment configuration
  database.py                SQLite lifecycle and transactions
  http.py                    JSON WSGI API
  receipt_import.py          CSV/JSON receipt parsing
  schemas.py                 Input validation
  service.py                 Inventory, sharing and audit use cases
  web_ui.py                  Allow-listed browser asset serving
web/                         Responsive browser workspace and static app shell
  assets/                    Browser CSS, JavaScript and icon
  manifest.webmanifest       Installable app metadata
  sw.js                      Static-only service worker
tests/                       Unit and API integration tests
.github/workflows/           GitHub Actions CI
Dockerfile                   Non-root application image
compose.yaml                 Hardened single-host deployment example
\`\`\`

## Architecture and limits

- [Architecture](docs/architecture.md)
- [API reference](docs/API.md)
- [Operations and backups](docs/operations.md)
- [Development guide](docs/development.md)
- [Security policy](SECURITY.md)
- [Development roadmap](docs/roadmap.md)

SQLite is appropriate for a single-host deployment with moderate write concurrency. Do not run multiple independent application replicas against separate local database files and expect shared state. A multi-host deployment requires a managed database such as PostgreSQL, database connection pooling, user identity and role management, and an explicit migration plan. Household tokens provide household-level access boundaries, not individual user roles.

## License

MIT. See [LICENSE](LICENSE).


## Audit integrity

Each household's audit events have a monotonically increasing sequence and a SHA-256 digest linked to the prior event. Database triggers reject ordinary UPDATE and DELETE statements. The GET /api/v1/audit/verify endpoint checks sequence continuity, previous-hash linkage, and event digests. The schema migration backfills existing audit events without discarding history.

This is tamper-evident application-level integrity, not cryptographic non-repudiation. An administrator who can directly alter the database file and recompute the chain can bypass in-database controls. Stronger guarantees require signed or immutable off-host audit anchoring. See docs/API.md, docs/architecture.md, and docs/operations.md.


## Browser workspace

PANTRY includes a responsive browser workspace served by the existing WSGI application at \`/\` (or \`/app\`). It uses the current backend and does not use seeded or hardcoded inventory data.

- Connect with a household ID and optional bearer token.
- Manage inventory lots and record restock, consumption, waste, and corrections.
- Review expiry groups and select the planning horizon.
- Browse open community shares, view household claims, complete collections, and withdraw your own listings.
- Preview CSV/JSON receipt imports before committing the batch.
- View inventory value, category mix, consumption, waste and audit-chain integrity.
- Switch between light and dark appearance; the shell is responsive on mobile.
- On HTTPS origins, the browser may install the application shell. The service worker only caches allow-listed static assets. API requests are always network-only.

See [the web workspace guide](docs/web-ui.md) for setup, connection and browser security details. Static web files can be located with \`PANTRY_WEB_ROOT\`; the Docker image sets it to \`/app/web\`.
