"""Development-only WSGI server; use Gunicorn for deployed environments."""
from wsgiref.simple_server import make_server

from .config import Settings
from .database import Database
from .http import PantryApplication
from .service import PantryService


def main() -> None:
    settings = Settings.from_environment()
    database = Database(settings.database_path)
    application = PantryApplication(PantryService(database), database, settings)
    print(f"PANTRY development server listening on http://{settings.host}:{settings.port}")
    with make_server(settings.host, settings.port, application) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
