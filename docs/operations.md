# Operations guide

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| \`PANTRY_ENV\` | \`development\`, \`test\`, \`staging\`, or \`production\` | \`development\` |
| \`PANTRY_DATABASE_PATH\` | SQLite database file | \`data/pantry.sqlite3\` |
| \`PANTRY_API_TOKEN\` | Privileged service-wide bearer token | unset |
| \`PANTRY_HOUSEHOLD_TOKENS\` | JSON map of household IDs to tokens (minimum 16 characters) | \`{}\` |
| \`PANTRY_MAX_REQUEST_BYTES\` | HTTP request body limit, 1 KiB to 10 MiB | \`1048576\` |
| \`PANTRY_HOST\` | Bind address | \`127.0.0.1\` |
| \`PANTRY_PORT\` | Bind port | \`8000\` |

Staging and production refuse to start without either a service token or at least one household token. Prefer household tokens for routine clients. \`PANTRY_API_TOKEN\` can access every household and must be treated as an administrative secret.

## Docker Compose

1. Copy \`.env.example\` to \`.env\`.
2. Replace the example with a unique high-entropy token for every household.
3. Run \`docker compose build\` and \`docker compose up -d\`.
4. Verify \`curl http://127.0.0.1:8000/health\` and inspect \`docker compose logs pantry\`.
5. Configure a TLS reverse proxy in front of the loopback-only published port. Do not expose the container's HTTP port directly to the public Internet.

The Compose file uses a named persistent volume for \`/app/data\`, a non-root user, a read-only root filesystem, dropped Linux capabilities, a no-new-privileges setting, and a health check.

## Backups and restore

For a consistent live backup, use SQLite's online backup API (\`sqlite3.Connection.backup\`) or stop the application before copying the database file. When using WAL mode, do not copy only the main \`.sqlite3\` file while writes are in progress and assume the copy is complete. Keep encrypted backups off-host and test restoration periodically.

For a basic stopped-service backup:

\`\`\`bash
docker compose stop pantry
mkdir -p backups
cp ./data/pantry.sqlite3 ./backups/pantry-$(date -u +%Y%m%dT%H%M%SZ).sqlite3
docker compose start pantry
\`\`\`

The exact host backup path depends on the configured volume. Restrict access to backups because they contain household inventory and audit data.

## Monitoring

- Poll \`GET /health\` for process/database health.
- Monitor container restarts, response latency, HTTP 4xx/5xx rates, SQLite disk usage, and backup age.
- Send application logs to a restricted log sink; avoid logging bearer tokens or request bodies.
- Alert on repeated 500/503 responses, disk exhaustion, and backup failures.

## Deployment boundaries

The bundled WSGI application is suitable for a single-host deployment backed by a local persistent volume. SQLite supports local concurrency but is not a shared multi-host database. For multiple app instances, move to PostgreSQL and introduce database connection pooling, managed secrets, per-user identity/roles, rate limiting, structured metrics, and tested disaster recovery. TLS, rate limiting, perimeter controls and user provisioning belong at the reverse proxy/hosting layer in this release.


## Audit integrity operations

Verify a household's entire audit chain after a restore, migration, or suspected database modification:

\`\`\`bash
curl -H "X-Household-ID: household-001" -H "Authorization: Bearer $PANTRY_TOKEN" http://127.0.0.1:8000/api/v1/audit/verify
\`\`\`

In unauthenticated local development, the Authorization header can be omitted. A valid result reports \`valid=true\` and the number of checked events. Investigate a false result before relying on downstream audit reports. The endpoint identifies the first invalid event and a reason code.

The audit chain is an in-database tamper-evidence control. Protect the database and backups with host permissions, encrypt off-host backups, and use an external immutable or signed hash anchor when a stronger audit trust boundary is required.


## Browser workspace

The browser workspace is served by the same application origin:

- Open \`/\` or \`/app\` after starting the PANTRY service.
- In local development, enter a household ID. Add a household token when token authentication is configured.
- In production, place the service behind HTTPS and configure unique household tokens. Browser credentials are retained only for the current tab session.
- Set \`PANTRY_WEB_ROOT\` when the \`web/\` directory is not located at the default repository path. The Docker image uses \`/app/web\`.

The optional service worker is registered only on HTTPS origins. It caches only the versioned static app shell and never intercepts \`/api/\` requests. Offline mode is therefore limited to loading the application shell; inventory data and mutations require a live API connection.
