"""Makes or updates the tables of a hosted database. Run before the website starts: python -m app.models.migrate"""
from pathlib import Path
from alembic import command
from alembic.config import Config
from ..config import settings

if __name__ == "__main__":
    if settings().db.startswith("sqlite"):
        print("No hosted database is connected, so there are no tables to make.")
    else:
        command.upgrade(Config(Path(__file__).resolve().parents[2] / "alembic.ini"), "head")
        print("The tables are ready.")
