"""Personal accounts. Never expose provider credentials or session digests."""
import logging
import os
import time
import secrets

import requests
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport.requests import Request
from google.oauth2 import id_token

from app.models import AccountProfile, EmailChallenge, User, UserCredential, UserSession
from app.services import auth


def personal(user):
    if user.email.lower().endswith("@demo.lezdezhet.test"):
        raise PermissionError("Shared demo accounts cannot be edited.")


def profile(db, user):
    item = db.get(AccountProfile, user.id)
    if not item:
        item = AccountProfile(user_id=user.id)
        db.add(item)
    return item


def details(db, user, token):
    item = db.get(AccountProfile, user.id)
    rows = db.scalars(select(UserSession).where(
        UserSession.user_id == user.id, UserSession.expires_at > int(time.time())
    ).order_by(UserSession.expires_at.desc()))
    return dict(avatar=item.avatar if item else "person", verified=bool(item and item.verified),
                google=bool(item and item.google_sub),
                has_key=bool(db.scalar(select(EmailChallenge.user_id).filter_by(
                    user_id=user.id, purpose="recovery").where(EmailChallenge.expires > int(time.time())))),
                sessions=[dict(current=row.token_digest == auth._digest(token),
                               expires=row.expires_at) for row in rows])


def revoke(db, user, token=None):
    stmt = delete(UserSession).where(UserSession.user_id == user.id)
    if token:
        stmt = stmt.where(UserSession.token_digest != auth._digest(token))
    return db.execute(stmt).rowcount


def mail_enabled():
    return bool(os.getenv("RESEND_API_KEY") and os.getenv("MAIL_FROM"))


def send_code(email, purpose, code):
    subject = "Password reset" if purpose == "reset" else "Confirm your email"
    requests.post("https://api.resend.com/emails", timeout=10, headers={
        "Authorization": "Bearer " + os.environ["RESEND_API_KEY"]
    }, json={"from": os.environ["MAIL_FROM"], "to": [email],
             "subject": "LezdeZheT · " + subject,
             "text": f"{subject}\n{code}\n15 минут · 15 минут ішінде · 15 minutes"}).raise_for_status()


def password_account(db, user):
    item = db.get(AccountProfile, user.id)
    return not (item and item.google_sub)


def issue_key(db, user, password):
    personal(user)
    credential = db.get(UserCredential, user.id, with_for_update=True)
    if user.role == "ADMIN" or not password_account(db, user) or not credential or credential.suspended:
        raise PermissionError("Password recovery unavailable.")
    if not auth.PASSWORDS.verify(password, credential.password_hash):
        raise ValueError("Invalid password.")
    key = secrets.token_hex(16)
    db.merge(EmailChallenge(user_id=user.id, purpose="recovery", digest=auth._digest(key),
                            expires=int(time.time()) + 365 * 86400))
    db.commit()
    return key


def request_code(db, email, purpose, tasks):
    if not mail_enabled():
        raise HTTPException(503, "Email delivery unavailable.")
    user = db.scalar(select(User).join(UserCredential, UserCredential.user_id == User.id)
                     .where(User.email == email.strip().lower(),
                            UserCredential.suspended.is_(False)).with_for_update())
    if not user or user.email.endswith("@demo.lezdezhet.test"):
        return
    if purpose == "reset" and not password_account(db, user):
        return
    now = int(time.time())
    old = db.get(EmailChallenge, (user.id, purpose))
    if old and old.expires > now + 840:
        return
    code = secrets.token_hex(12)
    db.merge(EmailChallenge(user_id=user.id, purpose=purpose,
                            digest=auth._digest(code), expires=now + 900))
    db.commit()
    tasks.add_task(deliver, user.email, purpose, code)


def deliver(email, purpose, code):
    try:
        send_code(email, purpose, code)
    except requests.RequestException:
        # Same public response for unknown addresses and delivery errors.
        logging.getLogger(__name__).warning("Email delivery failed for %s", purpose)


def consume(db, user, purpose, code, password=None):
    if not user:
        raise ValueError("Invalid or expired code.")
    personal(user)
    credential = db.get(UserCredential, user.id, with_for_update=True)
    if not credential or credential.suspended:
        raise ValueError("Invalid or expired code.")
    if password is not None and (not password_account(db, user) or (purpose == "recovery" and user.role == "ADMIN")):
        raise ValueError("Invalid or expired code.")
    used = db.execute(delete(EmailChallenge).where(
        EmailChallenge.user_id == user.id, EmailChallenge.purpose == purpose,
        EmailChallenge.digest == auth._digest(code.strip()), EmailChallenge.expires > int(time.time())))
    if used.rowcount != 1:
        raise ValueError("Invalid or expired code.")
    if purpose != "recovery":
        profile(db, user).verified = True
    if password is not None:
        if not auth._valid_password(password):
            raise ValueError("Use 12 to 128 characters.")
        credential.password_hash = auth.PASSWORDS.hash(password)
        db.execute(delete(EmailChallenge).where(EmailChallenge.user_id == user.id))
        revoke(db, user)
    db.commit()


def google_claims(token, audience):
    return id_token.verify_oauth2_token(token, Request(), audience)


def google_login(db, token):
    audience = os.getenv("GOOGLE_CLIENT_ID")
    if not audience:
        raise HTTPException(503, "Google sign-in unavailable.")
    try:
        claims = google_claims(token, audience)
    except TransportError:
        raise HTTPException(503, 'Google sign-in temporarily unavailable.') from None
    except (ValueError, GoogleAuthError):
        raise HTTPException(401, "Invalid Google credential.") from None
    email = claims.get("email", "").lower()
    sub = claims.get("sub")
    if not sub or not email or claims.get("email_verified") is not True:
        raise HTTPException(401, "Verified Google email required.")
    item = db.scalar(select(AccountProfile).where(AccountProfile.google_sub == sub))
    if item:
        user = db.get(User, item.user_id)
        if db.get(UserCredential, user.id).suspended or user.email != email:
            raise PermissionError("Account unavailable.")
    else:
        # Never link an existing local identity by matching email alone.
        if db.scalar(select(User.id).where(User.email == email)):
            raise HTTPException(409, "Use your existing password to sign in.")
        if len(email) > 120 or "@" not in email or email.endswith("@demo.lezdezhet.test"):
            raise ValueError("Invalid email.")
        user = User(email=email, name=(claims.get("name") or email.split("@")[0])[:100],
                    role="PASSENGER")
        db.add(user)
        try:
            db.flush()
            db.add(UserCredential(user_id=user.id, password_hash=auth.PASSWORDS.hash(secrets.token_urlsafe(32))))
            db.add(AccountProfile(user_id=user.id, verified=True, google_sub=sub))
            db.flush()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, "Account already exists.") from None
    return auth.issue_session(db, user)
