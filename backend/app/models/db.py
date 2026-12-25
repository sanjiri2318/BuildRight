import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text, UniqueConstraint, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker
from ..config import settings


def _id() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    language: Mapped[str] = mapped_column(String(2), default="en")
    created_at: Mapped[datetime] = mapped_column(default=now)
    projects: Mapped[list["Project"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    rule_set: Mapped[str] = mapped_column(String(20), default="tn_2019")
    version: Mapped[int] = mapped_column(Integer, default=0)      # the version on screen; undo and redo move it
    created_at: Mapped[datetime] = mapped_column(default=now)
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)
    user: Mapped[User] = relationship(back_populates="projects")
    plans: Mapped[list["PlanRow"]] = relationship(cascade="all, delete-orphan", order_by="PlanRow.version")
    messages: Mapped[list["Message"]] = relationship(cascade="all, delete-orphan", order_by="Message.id")


class PlanRow(Base):
    """A full snapshot per version."""
    __tablename__ = "plans"
    __table_args__ = (UniqueConstraint("project_id", "version"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    floors: Mapped[int] = mapped_column(Integer, default=1)
    plot_json: Mapped[dict] = mapped_column(JSON)
    rooms_json: Mapped[list] = mapped_column(JSON)
    openings_json: Mapped[dict] = mapped_column(JSON)             # doors and windows
    structure_json: Mapped[dict] = mapped_column(JSON)            # walls and pillars
    checks_json: Mapped[list] = mapped_column(JSON)
    operations: Mapped[list["OperationRow"]] = relationship(cascade="all, delete-orphan", order_by="OperationRow.seq")


class OperationRow(Base):
    __tablename__ = "operations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    plan_id: Mapped[str] = mapped_column(ForeignKey("plans.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    op_type: Mapped[str] = mapped_column(String(30))
    params_json: Mapped[dict] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(4))                # ai or user
    undone: Mapped[bool] = mapped_column(Boolean, default=False)


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(4))                  # user or ai
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=now)


class Attempt(Base):
    """A wrong password or a new account, kept for a day to slow down guessing."""
    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(80), index=True)
    at: Mapped[datetime] = mapped_column(default=now)


@event.listens_for(Engine, "connect")
def _foreign_keys(conn, _):
    if type(conn).__module__.startswith("sqlite3"):
        conn.execute("PRAGMA foreign_keys=ON")


def _engine():
    url = settings().db
    if url.startswith("sqlite:///"):
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        return create_engine(url, connect_args={"check_same_thread": False})
    return create_engine(url, pool_pre_ping=True, pool_recycle=300)


engine = _engine()
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db
