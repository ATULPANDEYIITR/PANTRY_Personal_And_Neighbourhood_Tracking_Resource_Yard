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

## Operational requirements

Run with \`PANTRY_ENV=production\` and configure a unique high-entropy token for each household. Keep tokens in a secret manager. Serve through HTTPS, restrict network ingress, rotate tokens after suspected exposure, and secure database files, logs and backups. Never commit \`.env\`, production secrets, real household records or backup files.

## Known limitations

The current release does not include individual-user authentication, role-based permissions, built-in rate limiting, encryption at rest, or a multi-host database. SQLite data must be protected by host and volume permissions. A service-wide \`PANTRY_API_TOKEN\` is an administrator credential with access across households.


## Audit-chain security boundary

PANTRY now assigns each audit event a per-household sequence number and SHA-256 hash linked to the preceding event. Database triggers reject ordinary UPDATE and DELETE statements, and a household-scoped verification endpoint checks sequence continuity, linkage, and event digests.

This provides application-level tamper evidence, not cryptographic non-repudiation. A privileged actor with direct database-file access can remove triggers and recompute the chain. Signed or immutable off-host anchoring is not yet implemented.
