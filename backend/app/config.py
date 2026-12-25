"""Settings from the environment (or a .env file beside requirements.txt)."""
import os
import secrets
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BUILDRIGHT_", env_file=BASE / ".env", extra="ignore")
    db: str = f"sqlite:///{(BASE / 'data' / 'buildright.db').as_posix()}"
    secret: str = ""                          # signs logins; created on first run when empty
    token_days: int = 7
    cors: list[str] = ["http://localhost:5173"]


@lru_cache
def settings() -> Settings:
    s = Settings()
    if not s.secret:
        path = BASE / "data" / "secret.key"
        path.parent.mkdir(exist_ok=True)
        if not path.exists():
            path.write_text(secrets.token_urlsafe(48), encoding="utf-8")
            os.chmod(path, 0o600)
        s.secret = path.read_text(encoding="utf-8").strip()
    return s
