import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AuthToken, User

LIFETIME = {
    "session": timedelta(days=14),
    "verify_email": timedelta(days=2),
    "reset_password": timedelta(hours=1),
}
_hasher = PasswordHasher()
# Each check takes 64 MB, so many sign-ins at once could use up a small server's memory.
_one_at_a_time = Lock()
# Checked when an email is unknown, so login takes the same time either way.
_DUMMY = _hasher.hash(secrets.token_hex())


def hash_password(password: str) -> str:
    with _one_at_a_time:
        return _hasher.hash(password)


def password_matches(user: User | None, password: str) -> bool:
    try:
        with _one_at_a_time:
            _hasher.verify(user.password_hash if user else _DUMMY, password)
    except VerifyMismatchError:
        return False
    return user is not None


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(db: Session, user: User, purpose: str) -> str:
    """Create a token and return it once. A new emailed link replaces the previous one."""
    dead = AuthToken.expires_at < datetime.now(UTC)
    if purpose != "session":
        dead = dead | (AuthToken.purpose == purpose)
    db.execute(delete(AuthToken).where(AuthToken.user_id == user.id, dead))
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + LIFETIME[purpose]
    db.add(AuthToken(token_hash=_digest(token), user_id=user.id, purpose=purpose, expires_at=expires))
    return token


def session_user(db: Session, token: str) -> User | None:
    return db.scalar(
        select(User).join(AuthToken).where(
            AuthToken.token_hash == _digest(token), AuthToken.purpose == "session",
            AuthToken.expires_at > datetime.now(UTC), User.status == "active",
        )
    )


def spend_token(db: Session, token: str, purpose: str) -> User | None:
    """Delete the token and return its owner. The delete makes it single-use, even for parallel requests."""
    user_id = db.scalar(
        delete(AuthToken).where(
            AuthToken.token_hash == _digest(token), AuthToken.purpose == purpose,
            AuthToken.expires_at > datetime.now(UTC),
        ).returning(AuthToken.user_id)
    )
    return db.get(User, user_id) if user_id else None
