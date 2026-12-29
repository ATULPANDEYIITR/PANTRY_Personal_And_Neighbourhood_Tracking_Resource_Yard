# PANTRY HTTP API reference

Base URL for local development: \`http://127.0.0.1:8000\`.

All responses use \`application/json\`. Except for \`GET /health\` and the public \`GET /api/v1/shares\` feed, routes require \`X-Household-ID\`. When bearer-token configuration is enabled, household routes require a matching \`Authorization: Bearer ...\` token. A household token is bound to one exact household ID. \`PANTRY_API_TOKEN\` is a privileged service-wide administrator credential.

## Inventory

### Create an inventory lot

\`POST /api/v1/items\`

\`\`\`json
{
  "name": "Red lentils",
  "category": "Pulses",
  "quantity": 2,
  "unit": "kg",
  "low_stock_threshold": 0.5,
  "expires_on": "2027-03-31",
  "location": "Dry pantry shelf",
  "unit_cost": 110
}
\`\`\`

Returns \`201\` and \`{ "item": { ... } }\`. Unknown fields, non-finite quantities, non-positive initial quantities, invalid dates, and invalid units are rejected.

### List inventory

\`GET /api/v1/items?low_stock=true&include_expired=false&limit=100&offset=0\`

The result is sorted by earliest expiry, with undated lots last. \`limit\` is from 1 to 200.

### Retrieve an item

\`GET /api/v1/items/{item_id}\`. An item belonging to another household returns \`404\`, not its data.

### Record a stock movement

\`POST /api/v1/items/{item_id}/adjustments\`

\`\`\`json
{"event_type":"consume","quantity":0.25,"note":"Used for lunch"}
\`\`\`

\`event_type\` is \`restock\`, \`consume\`, \`waste\`, or \`adjustment\`. The first three accept a positive quantity; \`adjustment\` accepts a signed non-zero delta. An operation that would take stock below zero returns \`409\`.

## Expiry and analytics

- \`GET /api/v1/expiry?within_days=7\` returns expired lots and lots due within the requested horizon (0–365 days).
- \`GET /api/v1/analytics?period_days=30\` returns inventory totals, stock valuation, low-stock/expiry counts, and event-derived consumption/waste metrics.
- \`GET /api/v1/audit?limit=100\` returns recent audit events for the selected household.

Expiry priority is deterministic date logic, not a trained prediction model.

## Neighbourhood sharing

### Create a listing

\`POST /api/v1/shares\`

\`\`\`json
{"item_id":"<item-id>","quantity":1,"pickup_area":"Central market","notes":"Pickup by arrangement"}
\`\`\`

The service reserves the quantity immediately. The listing's pickup area should be coarse; do not put a home address or phone number in \`pickup_area\` or \`notes\`.

### Browse listings

\`GET /api/v1/shares?status=open&limit=100\`

The public projection includes only listing ID, item name, quantity, unit, pickup area, status and creation time. It omits household ID, item ID and private notes. Mutation responses use the same restricted projection.

### State transitions

- \`POST /api/v1/shares/{listing_id}/claim\` with the recipient household token changes an open listing to reserved.
- \`POST /api/v1/shares/{listing_id}/fulfill\` with the same recipient household creates an inventory lot for the recipient and marks the listing fulfilled.
- \`POST /api/v1/shares/{listing_id}/withdraw\` with the donor household token withdraws an open or reserved listing and returns reserved stock to the donor. The previous claimant cannot fulfil a withdrawn listing.

Only open listings can be claimed. A household cannot claim its own listing. The current API does not provide chat, delivery logistics, identity verification, or dispute handling.

## Receipt imports

\`POST /api/v1/receipts/preview\` validates without writing. \`POST /api/v1/receipts/import\` persists the entire batch in a single transaction.

CSV example payload:

\`\`\`json
{
  "format": "csv",
  "content": "name,quantity,unit,unit_cost\\nRice,2,kg,60\\nOil,1,litre,140\\n"
}
\`\`\`

JSON example payload:

\`\`\`json
{
  "format": "json",
  "content": [
    {"name":"Rice","quantity":2,"unit":"kg","unit_cost":60},
    {"name":"Oil","quantity":1,"unit":"litre","unit_cost":140}
  ]
}
\`\`\`

Receipt import accepts up to 500 rows and 1 MB of CSV content. Parsing is local; no OCR or external receipt provider is called.

## Error format

Errors use \`{ "error": { "code": "...", "message": "..." } }\`.

| Status | Meaning |
|---|---|
| 400 | Invalid JSON, validation failure or invalid query parameter |
| 401 | Missing or invalid bearer token |
| 404 | Route or household-scoped resource not found |
| 409 | Invalid state transition or stock underflow |
| 413 | Request body exceeds configured limit |
| 415 | Request body is not \`application/json\` |
| 500 | Unexpected server error; details remain in server logs |
| 503 | Database health check failed |


## Audit integrity verification

### Verify the audit chain

\`GET /api/v1/audit/verify\`

The endpoint verifies the complete audit chain for the selected household. It checks that sequence numbers are contiguous from 1, each \`previous_hash\` matches the preceding \`event_hash\`, and each \`event_hash\` matches the canonical SHA-256 digest. Authentication and household scoping are identical to the other private audit routes.

A valid response is:

\`\`\`json
{
  "valid": true,
  "events_checked": 12,
  "first_invalid_event_id": null,
  "reason": null
}
\`\`\`

An invalid chain returns \`valid=false\`, the number of preceding events checked, the first invalid event ID, and a machine-readable reason: \`sequence_mismatch\`, \`previous_hash_mismatch\`, or \`event_hash_mismatch\`. An empty audit history is valid with zero events checked.

The database migration assigns sequence numbers and hashes to existing audit events. Database triggers reject \`UPDATE\` and \`DELETE\` statements against \`audit_events\`. These controls make casual or accidental modification detectable, but they do not protect against an administrator who can rewrite the database file and recompute the entire chain. For stronger non-repudiation, anchor signed hashes outside the host.


## Household share management

The public share feed does not expose a recipient's claimed listings or a donor's private listing management view. Two household-authenticated routes provide these views without returning internal household IDs, item IDs, claimant IDs, or private notes.

### List shares claimed by this household

\`GET /api/v1/shares/claimed?limit=100\`

Returns reserved share listings where the authenticated \`X-Household-ID\` is the claimant. The response is an allow-listed public projection with listing ID, item name, quantity, unit, pickup area, status and creation time.

### List this household's own listings

\`GET /api/v1/shares/mine?limit=100\`

Returns listings created by the authenticated household, including their current state. The same restricted projection is used; donor notes and internal identifiers are not returned. The donor may withdraw an open or reserved listing using the existing \`POST /api/v1/shares/{listing_id}/withdraw\` route.

The browser workspace uses these endpoints to keep open offers, claims and donor listings as separate views.
