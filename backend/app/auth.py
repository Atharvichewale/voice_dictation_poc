"""Password login with a server-side session. The cookie holds a random token; the database holds only its hash."""
import hashlib
import hmac
import secrets
import time
from datetime import timedelta, timezone

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from .config import get_settings
from .db import LoginSession, Teacher, get_db, now

COOKIE = "dictation_session"
_failures: dict[str, list[float]] = {}        # per process; enough for a single-server pilot
WINDOW_S, MAX_FAILURES = 300, 8


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return salt.hex() + ":" + hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def check_password(password: str, stored: str) -> bool:
    salt, digest = stored.split(":")
    got = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1).hex()
    return hmac.compare_digest(got, digest)


_DUMMY = hash_password(secrets.token_hex(8))


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def log_in(db: Session, username: str, password: str) -> tuple[Teacher, str]:
    key, t = username.strip().lower(), time.monotonic()
    recent = [x for x in _failures.get(key, []) if t - x < WINDOW_S]
    if len(recent) >= MAX_FAILURES:
        raise HTTPException(429, "Too many wrong passwords. Wait 5 minutes and try again.")
    teacher = db.query(Teacher).filter_by(username=key).first()
    ok = check_password(password, teacher.password_hash if teacher else _DUMMY)
    if not teacher or not ok:
        if len(_failures) > 10_000:
            _failures.clear()
        _failures[key] = recent + [t]
        raise HTTPException(401, "That username and password don't match.")
    _failures.pop(key, None)
    token = secrets.token_urlsafe(32)
    db.query(LoginSession).filter(LoginSession.expires_at < now()).delete()
    db.add(LoginSession(token_hash=_digest(token), teacher_id=teacher.id, expires_at=now() + timedelta(days=get_settings().session_days)))
    db.commit()
    return teacher, token


def log_out(db: Session, token: str | None):
    if token:
        db.query(LoginSession).filter_by(token_hash=_digest(token)).delete()
        db.commit()


def current_teacher(db: Session = Depends(get_db), token: str | None = Cookie(None, alias=COOKIE)) -> Teacher:
    s = db.get(LoginSession, _digest(token)) if token else None
    if s:
        expires = s.expires_at if s.expires_at.tzinfo else s.expires_at.replace(tzinfo=timezone.utc)
        if expires > now():
            return db.get(Teacher, s.teacher_id)
    raise HTTPException(401, "Please log in.")


def current_admin(teacher: Teacher = Depends(current_teacher)) -> Teacher:
    if not teacher.is_admin:
        raise HTTPException(403, "Only an administrator can do this.")
    return teacher
