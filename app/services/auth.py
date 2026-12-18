"""Account registration, password verification, and revocable sessions."""

from datetime import datetime
import hashlib
import re
import secrets
import time

from pwdlib import PasswordHash
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import UserRole, MANAGED_ROLES
from app.services.audit import record
from app.models import AccountProfile, LastLogin, NannyDriver, DriverPause
from app.models import OperatorSegmentGrant, User, UserCredential, UserSession

PASSWORDS = PasswordHash.recommended()
DUMMY_HASH = PASSWORDS.hash(secrets.token_urlsafe(32))
SESSION_TTL = 8 * 60 * 60


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _valid_password(password: str) -> bool:
    return 12 <= len(password) <= 128


def _create_account(db: Session, name: str, email: str, password: str, role: UserRole) -> User:
    name, email = name.strip(), email.strip().lower()
    if not 1 <= len(name) <= 100:
        raise ValueError("Enter a name of up to 100 characters.")
    if len(email) > 120 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Enter a valid email address.")
    if not _valid_password(password):
        raise ValueError("Use a password from 12 to 128 characters.")
    if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise ValueError("An account with this email already exists.")
    user = User(name=name, email=email, role=role.value)
    try:
        db.add(user)
        db.flush()
        db.add(UserCredential(user_id=user.id, password_hash=PASSWORDS.hash(password)))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("An account with this email already exists.") from exc
    return user


def register_passenger(db: Session, name: str, email: str, password: str) -> User:
    if email.strip().lower().endswith("@demo.lezdezhet.test"):
        raise ValueError("This email domain is reserved for demo accounts.")
    return _create_account(db, name, email, password, UserRole.PASSENGER)


def create_administrator(db: Session, name: str, email: str, password: str) -> User:
    return _create_account(db, name, email, password, UserRole.ADMIN)


def retire_demo_admin(db: Session) -> None:
    user = db.scalar(select(User).filter_by(email="admin@demo.lezdezhet.test").with_for_update())
    if not user:
        return
    credential = db.get(UserCredential, user.id)
    if credential and not credential.suspended:
        credential.suspended = True
        credential.password_hash = PASSWORDS.hash(secrets.token_urlsafe(32))
        record(db, user.id, "demo_admin_retired", "user", user.id, "Startup migration")
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))


def promote_google(db: Session, email: str) -> None:
    """Maintenance only. Caller owns the transaction."""
    user = db.scalar(select(User).filter_by(email=email.strip().lower()).with_for_update())
    profile = db.get(AccountProfile, user.id) if user else None
    if not profile or not profile.verified or not profile.google_sub or user.email.endswith("@demo.lezdezhet.test"):
        raise ValueError("Verified Google account required.")
    credential = db.get(UserCredential, user.id, with_for_update=True)
    if not credential or credential.suspended or user.role != UserRole.PASSENGER.value:
        raise ValueError("Expected an active passenger.")
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    user.role = UserRole.ADMIN.value
    record(db, user.id, "role_changed", "user", user.id, "Maintenance: PASSENGER -> ADMIN")


def sign_in(db: Session, email: str, password: str) -> str | None:
    if not _valid_password(password) or len(email) > 120:
        return None
    account = db.execute(
        select(User, UserCredential)
        .join(UserCredential, UserCredential.user_id == User.id)
        .where(User.email == email.strip().lower())
    ).one_or_none()
    if account is None:
        PASSWORDS.verify(password, DUMMY_HASH)
        return None
    user, credential = account
    if not PASSWORDS.verify(password, credential.password_hash) or credential.suspended:
        return None

    if user.role == UserRole.ADMIN.value:
        profile = db.get(AccountProfile, user.id)
        if user.email == "admin@demo.lezdezhet.test" or (profile and profile.google_sub):
            return None
    return issue_session(db, user)


def issue_session(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    db.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at <= now))
    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    stamp = insert(LastLogin).values(user_id=user.id, logged_at=datetime.utcnow())
    db.execute(stamp.on_conflict_do_update(
        index_elements=[LastLogin.user_id], set_={"logged_at": stamp.excluded.logged_at},
        where=LastLogin.logged_at < stamp.excluded.logged_at,
    ))
    db.add(UserSession(token_digest=_digest(token), user_id=user.id, expires_at=now + SESSION_TTL))
    db.commit()
    return token


def session_user(db: Session, token: str | None) -> User | None:
    if not token:
        return None
    return db.scalar(
        select(User)
        .join(UserCredential, UserCredential.user_id == User.id)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.token_digest == _digest(token),
            UserSession.expires_at > int(time.time()),
            UserCredential.suspended.is_(False),
        )
    )


def sign_out(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_digest == _digest(token)))
    db.commit()


def update_account(db: Session, token: str, user_id: int, role: UserRole, suspended: bool) -> None:
    actor = session_user(db, token)
    if actor is None or actor.role != UserRole.ADMIN.value:
        raise PermissionError("Administrator access is required.")
    user = db.get(User, user_id)
    credential = db.get(UserCredential, user_id)
    if user is None or credential is None:
        raise ValueError("Registered account not found.")
    if user.role.upper() == UserRole.ADMIN.value or role not in MANAGED_ROLES:
        raise ValueError("Manage administrator accounts from the command line.")
    if (user.role, credential.suspended) == (role.value, suspended):
        return
    db.execute(delete(NannyDriver).where(NannyDriver.user_id == user.id))
    if role != UserRole.DRIVER:
        db.execute(delete(DriverPause).where(DriverPause.user_id == user.id))
    if role != UserRole.OPERATOR:
        db.execute(delete(OperatorSegmentGrant).where(OperatorSegmentGrant.user_id == user.id))
    if user.role != role.value:
        record(db, actor.id, "role_changed", "user", user.id, f"{user.role} -> {role.value}")
    if credential.suspended != suspended:
        record(db, actor.id, "suspension_changed", "user", user.id, str(suspended))
    user.role = role.value
    credential.suspended = suspended
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.commit()
