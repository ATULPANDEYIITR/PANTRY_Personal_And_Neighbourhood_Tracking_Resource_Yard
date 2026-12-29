# PANTRY browser workspace

## Overview

The PANTRY browser workspace is a responsive client for the existing WSGI application and household-scoped API. It is served from the same origin at \`/\` and \`/app\`; no separate frontend server or JavaScript framework is required.

The browser client displays live API data. It does not seed example inventory or pretend to connect to an external provider.

## Start the application

### Local development

Install the project, then start the existing development server:

    python -m pip install -e ".[dev,server]"
    pantry-dev

Open \`http://127.0.0.1:8000/\`. Enter the household ID. When API token authentication is enabled, supply that household's bearer token.

### Docker

The image copies the \`web/\` directory and sets:

    PANTRY_WEB_ROOT=/app/web

Build and start using the existing Docker Compose instructions. Place a TLS reverse proxy in front of the application for non-local use.

For a custom deployment, set \`PANTRY_WEB_ROOT\` to the absolute path of the checked-out or mounted web directory.

## Workspace modules

| Module | Capabilities |
|---|---|
| Overview | Inventory summary, stock value, expiry alerts, category mix and quick actions |
| My inventory | Search, status filters, item registration, stock movement, CSV export |
| Expiry planner | 7/14/30/90/365-day horizons, overdue/today/upcoming groups, waste recording |
| Neighbourhood | Open listings, claims for this household, own listings, claim/fulfil/withdraw |
| Insights | Current inventory value, consumption/waste totals, category mix and waste ratio |
| Activity & trust | Recent household events and SHA-256 audit-chain verification |

The client uses existing endpoints for inventory, expiry, analytics, receipts, shares and audit events. Two additional household-scoped endpoints power claim and donor management:

- \`GET /api/v1/shares/claimed\`
- \`GET /api/v1/shares/mine\`

## User experience

- Layout adapts from desktop sidebar to mobile navigation.
- Light and dark appearances are available.
- Search can be opened with \`/\`; \`N\` opens the new-item dialog when focus is not in a form control.
- Dialogs support Escape to close, visible labels, status messages and confirmation toasts.
- Reduced-motion preferences are respected by the CSS.
- Colour is paired with text labels for stock and listing status.

## Session and security model

The household ID and bearer token are held in \`sessionStorage\` for the current browser tab. The token is not placed in persistent local storage, URL parameters, service-worker caches or client logs. Disconnect removes the current tab's connection and claim state.

Static files are served from an explicit allow-list. Requests for arbitrary filesystem paths are not mapped to files. Static responses include a Content Security Policy, \`X-Content-Type-Options\`, \`X-Frame-Options\`, Referrer-Policy and restrictive Permissions-Policy headers.

The app manifest is available to browsers that support installation. The service worker is registered only on HTTPS origins and caches only the allow-listed static app shell. Requests under \`/api/\` are never cached or served from cache.

## Offline boundary

The service worker may load the static shell while offline after it has been cached. Inventory data, analytics, receipt import, share operations and all other API features require a live network and authenticated server connection. PANTRY does not silently queue offline stock changes.

## Quality checks

CI checks the browser JavaScript syntax using Node, validates the web manifest as JSON, runs the Python test matrix, and builds the Docker image. Web UI integration tests verify static response headers, asset allow-list behaviour, manifest loading and filesystem traversal rejection.

## Known limitations

- No individual-user authentication or role-based permissions; household tokens remain the authorization boundary.
- No offline data cache or offline mutation queue.
- No push notifications, OCR provider, barcode lookup or third-party map integration.
- Browser compatibility depends on current support for ES modules' underlying browser platform features, Fetch, session storage and optional service workers.
