# Engineering roadmap

## Delivered in the operational-platform branch

- Versioned SQLite persistence, transactional inventory events, and household-scoped queries.
- Stock registration, restock, consumption, waste and signed adjustment workflows.
- Expiry reports, first-expiring-first-out utilities and explainable rule-based expiry prioritisation.
- Household-scoped audit history and inventory/food-waste analytics.
- Neighbourhood sharing lifecycle with reservation, claim, fulfilment and withdrawal.
- CSV/JSON receipt preview and atomic import.
- WSGI API, bearer authentication, household-token map, request-size limits and error handling.
- Container deployment example, CI checks, dependency automation and operator documentation.

## Delivered in the audit-integrity development branch

- Schema v2 migration that preserves and backfills existing audit history.
- Per-household monotonically increasing audit sequence numbers.
- Canonical SHA-256 event digests linked to the preceding event.
- Database triggers that reject ordinary audit-event updates and deletes.
- Service-level chain verification and GET /api/v1/audit/verify.
- Regression coverage for valid chains, household isolation, migration backfill, tampering detection, append-only enforcement, and the HTTP verification route.

## Prioritized next milestones

1. PostgreSQL repository implementation and migration test strategy for multi-host operation.
2. Individual user identity, household membership, invitations, and roles (owner, member, read-only, moderator).
3. Web frontend with accessible inventory, expiry, sharing and analytics screens.
4. Notifications through an explicitly configured email/push provider with user consent.
5. Optional OCR integration behind a provider interface, with confidence scores and human review before import.
6. Rate limiting, structured metrics, OpenTelemetry traces, and external error reporting.
7. Data retention controls, household export/deletion workflows, and encrypted backup automation.
8. Signed off-host audit anchoring for stronger non-repudiation guarantees.
9. End-to-end tests against a deployed staging environment and load tests against the selected production database.

No provider integration, frontend, ML model, external audit anchor, or production deployment should be represented as delivered until it is implemented and verified.
