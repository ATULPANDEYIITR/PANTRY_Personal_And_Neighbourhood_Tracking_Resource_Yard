# PANTRY architecture

## Scope

PANTRY is a single-service Python WSGI application. The current implementation provides a persistent inventory and neighbourhood resource-sharing API. It deliberately does not claim to provide a browser frontend, an OCR provider, a notification broker, or enterprise user identity.

## Components

1. \`config.py\` loads and validates environment-based runtime configuration.
2. \`http.py\` implements the JSON WSGI boundary, request limits, authentication checks, route dispatch, and error translation.
3. \`schemas.py\` validates and normalises external payloads before they reach business logic.
4. \`service.py\` contains transactional use cases. Each command commits its database changes and its audit event together.
5. \`database.py\` owns SQLite connection setup and schema version checks. SQL migrations live under \`migrations/\`.
6. \`receipt_import.py\` parses bounded CSV and JSON receipt payloads before an atomic import.
7. \`expiry.py\` and the \`app/services\` adapters provide deterministic FIFO and expiry-priority helpers.
8. \`wsgi.py\` exposes \`application\` for Gunicorn. \`server.py\` is a development-only server.

## Data model

- \`pantry_items\`: household-owned inventory lots, quantity, unit, threshold, location, expiry and unit cost.
- \`inventory_events\`: stock movement ledger for stock-in, consumption, waste, adjustment and sharing movements.
- \`share_listings\`: a state machine (\`open\`, \`reserved\`, \`fulfilled\`, \`withdrawn\`) with coarse pickup-area information.
- \`audit_events\`: household-scoped records of domain mutations and non-sensitive event metadata.

Foreign keys, check constraints and indexes protect basic invariants and support common household/expiry/event queries. SQLite uses foreign keys, a busy timeout and WAL mode on file-backed databases.

## Data flow

\`HTTP request -> bearer authentication -> household header -> schema validation -> service transaction -> SQLite -> JSON response\`

The service uses parameterised SQL. Household IDs are included in private item lookups and list queries. The neighbourhood listing endpoints return an allow-listed public projection rather than the underlying database row.

## Transaction boundaries

Item creation, receipt batch import, stock adjustments, listing reservation, claim, fulfilment, and withdrawal use explicit database transactions. Receipt rows are fully validated before insertion. Inventory movement and its audit record are written in the same transaction as the resulting quantity change.

## Security boundaries

- \`/health\` is public and returns only process/database health.
- Development mode is unauthenticated for local-only use.
- Production configuration requires a service administrator token or a household-token map.
- A household token is checked against the supplied \`X-Household-ID\`; changing the header without the matching token is rejected.
- \`PANTRY_API_TOKEN\` is a privileged service-wide credential and can access every household.
- Request bodies are size-bounded, JSON input is validated, responses are not cacheable, and internal exception traces are kept in server logs rather than API responses.
- Share API responses omit private household identifiers, inventory identifiers and private notes.

## Scaling and consistency

SQLite WAL improves single-host reader/writer behaviour, but does not turn a local database file into a multi-host datastore. Deploy one application service with a durable volume. For horizontal scaling, move persistence to PostgreSQL, then add database-backed identity, per-user roles, connection pooling, rate limiting, observability exports, and a migration/backup strategy.


## Audit integrity

The v2 migration adds sequence, \`previous_hash\`, and \`event_hash\` fields and backfills existing records in deterministic per-household order. New events append to their household chain. UPDATE and DELETE triggers reject ordinary mutations of \`audit_events\`. The verification use case checks contiguous sequence numbers, previous-hash links, and SHA-256 digests.

The chain is tamper-evident, not a remote trust anchor. A database administrator who can replace the database file can remove triggers and recompute hashes. Stronger non-repudiation requires external signed or immutable hash anchoring.


## Browser workspace

The static web client lives under \`web/\` and is served by an explicit path allow-list in \`web_ui.py\`. It is mounted by the existing WSGI boundary and continues to call the same household-scoped JSON API. No second application server or frontend runtime is required.

The workspace stores the household ID and bearer token in tab-scoped session storage, not persistent local storage. The service worker caches only the known static app shell; API endpoints are excluded from cache handling. Static responses include a same-origin Content Security Policy, no-sniff and frame-denial headers. \`PANTRY_WEB_ROOT\` selects the static asset directory for container or custom deployments.
