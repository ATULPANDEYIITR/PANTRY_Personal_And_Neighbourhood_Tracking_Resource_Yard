# Security policy

## Supported release

Security improvements are currently made on the active development branch. The default branch may not yet contain this work until its pull request is reviewed and merged.

## Reporting a vulnerability

Do not publish credentials, household records, exploit details, or personal information in public issues. Use GitHub's private vulnerability reporting for this repository when available. If private reporting is unavailable, contact the repository owner through a private channel and provide a minimal reproduction without real household data.

## Current controls

- Parameterised SQL and household-scoped private item queries.
- Database constraints, foreign keys, transaction boundaries and a movement ledger.
- Household-specific bearer-token mapping with constant-time token comparison.
- Optional service-wide administrator token; it is privileged and must not be shared with ordinary clients.
- Bounded HTTP request bodies, strict schema validation, safe public share projections, and non-cacheable JSON responses.
- Audit records for inventory and sharing mutations.
- Per-household audit sequence numbers and SHA-256 hash chaining.
- Database triggers that reject ordinary UPDATE and DELETE statements against audit events.
- A household-scoped verification endpoint that checks ordering, linkage, and event digests.

## Operational requirements

Run with PANTRY_ENV=production and configure a unique high-entropy token for each household. Keep tokens in a secret manager. Serve through HTTPS, restrict network ingress, rotate tokens after suspected exposure, and secure database files, logs and backups. Never commit .env, production secrets, real household records or backup files.

## Known limitations

The audit chain provides in-database tamper evidence, not cryptographic non-repudiation. A privileged actor with direct database-file access can remove triggers and recompute the chain; signed or immutable off-host anchoring is not yet implemented. The application does not include individual-user authentication, role-based permissions, built-in rate limiting, encryption at rest, or a multi-host database. SQLite data must be protected by host and volume permissions. A service-wide PANTRY_API_TOKEN is an administrator credential with access across households.
