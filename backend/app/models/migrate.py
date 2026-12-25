"""Makes or updates the tables of a hosted database. Run before the website starts: python -m app.models.migrate"""
import os
from pathlib import Path
from alembic import command
from alembic.config import Config
from ..config import settings

if __name__ == "__main__":
    if settings().db.startswith("sqlite"):
        print("No hosted database is connected, so there are no tables to make.")
    elif os.environ.get("VERCEL_ENV", "production") != "production":
        print("This is only a preview, so the tables of the live website stay as they are.")
    else:
        command.upgrade(Config(Path(__file__).resolve().parents[2] / "alembic.ini"), "head")
        print("The tables are ready.")
