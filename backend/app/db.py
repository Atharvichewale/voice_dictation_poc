"""Tables. Audio is never stored; questions are stored only after a teacher approves them."""
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from .config import get_settings


def now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    type_annotation_map = {dict: JSON, list: JSON, datetime: DateTime(timezone=True)}


class Teacher(Base):
    __tablename__ = "teachers"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(60), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    is_admin: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=now)


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("teachers.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime]


class Paper(Base):
    __tablename__ = "papers"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("teachers.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    subject: Mapped[str] = mapped_column(String(100))
    language: Mapped[str] = mapped_column(String(2))
    total_marks: Mapped[int]
    mix: Mapped[dict] = mapped_column(default=dict)          # {"mcq": 5, "short_answer": 3}
    created_at: Mapped[datetime] = mapped_column(default=now)
    questions: Mapped[list["Question"]] = relationship(cascade="all, delete-orphan", order_by="Question.created_at")


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    paper_id: Mapped[str] = mapped_column(ForeignKey("papers.id", ondelete="CASCADE"), index=True)
    card: Mapped[dict]
    transcript: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(default=now)


class EditLog(Base):
    """One row per approval or later edit. Outlives the question so pilot numbers stay correct."""
    __tablename__ = "edit_log"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("teachers.id"), index=True)
    question_id: Mapped[str] = mapped_column(String(32), index=True)
    kind: Mapped[str] = mapped_column(String(10))            # approved | edited
    dictated: Mapped[bool] = mapped_column(default=True)
    changed_fields: Mapped[list] = mapped_column(default=list)
    seconds: Mapped[Optional[float]] = mapped_column(Float)
    at: Mapped[datetime] = mapped_column(default=now)


class AudioUsage(Base):
    """Seconds only, for the cost estimate."""
    __tablename__ = "audio_usage"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    teacher_id: Mapped[str] = mapped_column(ForeignKey("teachers.id"), index=True)
    raw_s: Mapped[float]
    billed_s: Mapped[float]
    at: Mapped[datetime] = mapped_column(default=now)


_url = get_settings().database_url
if _url.startswith("postgres://") or _url.startswith("postgresql://"):
    _url = "postgresql+psycopg://" + _url.split("://", 1)[1]
_sqlite = _url.startswith("sqlite")
engine = create_engine(_url, pool_pre_ping=True, connect_args={"check_same_thread": False} if _sqlite else {})
if _sqlite:
    @event.listens_for(engine, "connect")
    def _foreign_keys(con, _):
        con.execute("PRAGMA foreign_keys=ON")
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_db():
    with SessionLocal() as db:
        yield db
