# Engineering roadmap

## Delivered in the development branch

- Versioned SQLite persistence, transactional inventory events, and household-scoped queries.
- Stock registration, restock, consumption, waste and signed adjustment workflows.
- Expiry reports, first-expiring-first-out utilities and explainable rule-based expiry prioritisation.
- Household-scoped audit history and inventory/food-waste analytics.
- Neighbourhood sharing lifecycle with reservation, claim, fulfilment and withdrawal.
- CSV/JSON receipt preview and atomic import.
- WSGI API, bearer authentication, household-token map, request-size limits and error handling.
- Container deployment example, CI checks, dependency automation and operator documentation.

## Recommended next milestones

1. PostgreSQL repository implementation and migration test strategy for multi-host operation.
2. Individual user identity, household membership, invitations, and roles (owner, member, read-only, moderator).
3. Browser experience refinements, accessibility audits and end-to-end interaction coverage.
4. Notifications through an explicitly configured email/push provider with user consent.
5. Optional OCR integration behind a provider interface, with confidence scores and human review before import.
6. Rate limiting, structured metrics, OpenTelemetry traces, and external error reporting.
7. Data retention controls, household export/deletion workflows, and encrypted backup automation.
8. End-to-end tests against a deployed staging environment and load tests against the selected production database.

No provider integration, frontend, ML model, or production deployment should be represented as delivered until it is implemented and verified.


## Delivered in the audit-integrity development branch

- Schema v2 migration that preserves and backfills existing audit history.
- Per-household monotonically increasing audit sequence numbers.
- Canonical SHA-256 event digests linked to the preceding event.
- Database triggers that reject ordinary audit-event updates and deletes.
- Service-level chain verification and GET /api/v1/audit/verify.
- Regression coverage for valid chains, household isolation, migration backfill, tampering detection, append-only enforcement, and the HTTP verification route.

## Next engineering opportunities

9. Signed off-host audit anchoring for stronger non-repudiation guarantees.
10. Idempotency keys for safe retried mutation requests and webhook processing.
11. Household data export, deletion, retention policies, and consent records.
12. Abuse prevention for public sharing, including rate limits, moderation, and listing reports.
13. Barcode/GTIN-assisted product entry with explicit source attribution.
14. Optional PWA/mobile client with offline queues and conflict handling.
15. OpenAPI schema generation and contract tests for the HTTP interface.
16. Query-plan review, additional indexes, and measured cache strategy for public feeds.
17. Structured logs, correlation IDs, OpenTelemetry metrics, and trace export.
18. SBOM generation, code scanning, secret scanning, and pinned CI actions.
19. Scheduled backup verification, recovery drills, and documented RPO/RTO targets.
20. Analytics for category-level waste trends and household inventory turnover.


## Delivered in the browser workspace development branch

- Responsive browser app shell served from the existing WSGI origin.
- Light/dark themes, mobile navigation, accessible keyboard shortcuts, and status/toast feedback.
- Inventory search, status filters, add-item and stock-adjustment workflows.
- Expiry planner with selectable reporting horizons and stock-waste recording.
- Neighbourhood shelf with open listings, household claim management, donor listings and withdrawal.
- Analytics panels using household inventory and recorded stock-movement data.
- CSV inventory export and receipt preview/import through existing backend endpoints.
- Static app manifest, SVG identity asset and static-only service-worker caching.
- Static path allow-list, Content Security Policy, and web/API integration tests.

The application shell is not a full offline inventory client. No API data is cached and no third-party notification, OCR or product lookup provider is enabled.
