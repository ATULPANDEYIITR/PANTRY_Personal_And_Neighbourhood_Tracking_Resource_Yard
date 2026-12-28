"""WSGI application entry point for Gunicorn and compatible servers."""
from .config import Settings
from .database import Database
from .http import PantryApplication
from .service import PantryService

settings = Settings.from_environment()
database = Database(settings.database_path)
service = PantryService(database)
application = PantryApplication(service, database, settings)
