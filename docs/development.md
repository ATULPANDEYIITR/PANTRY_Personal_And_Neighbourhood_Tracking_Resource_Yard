# Development guide

## Project setup

Use Python 3.10 or newer. Create an isolated virtual environment and install the project in editable mode:

\`\`\`bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev,server]"
\`\`\`

On Windows PowerShell, activate with \`.venv\\Scripts\\Activate.ps1\`.

## Run tests

\`\`\`bash
python -m pytest -q
python -m compileall -q src app tests
ruff check --select E4,E7,E9,F src app tests
python scripts/export_runtime_requirements.py --output .runtime-requirements.txt
pip-audit --requirement .runtime-requirements.txt
\`\`\`

The tests use temporary SQLite databases. They do not require production credentials or live third-party services.

## Run the development server

\`\`\`bash
PANTRY_ENV=development PANTRY_DATABASE_PATH=data/pantry.sqlite3 pantry-dev
\`\`\`

The server binds to \`127.0.0.1:8000\` by default. Development mode is intentionally unauthenticated; do not expose it to public networks.

## Adding a domain operation

1. Add strict external input validation in \`schemas.py\`.
2. Implement the use case in \`service.py\` with a transaction.
3. Write the inventory movement and audit event in the same transaction as state changes.
4. Add a route in \`http.py\` with household scope and safe response projection.
5. Add unit and WSGI integration tests.
6. Update \`docs/API.md\`, architecture notes and the README when behaviour changes.

Use parameterised SQL. Do not mix data from different households. Public neighbourhood responses must use explicit allow-lists rather than serialising entire database rows.

## Compatibility

The top-level \`app/\` modules are compatibility adapters retained from the starter scaffold. New application behaviour belongs in \`src/pantry_personal_and_neighbourhood_tracking_resource_yard/\`.
