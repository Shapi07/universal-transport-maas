from sqlalchemy.orm import Session
from app.database import build_engine, init_db, DEMO_PASSWORD
from app.models import User, UserCredential, AccountProfile
from app.services import auth, accounts


def test_cutover(tmp_path, monkeypatch):
    engine = build_engine(f"sqlite:///{tmp_path / 'admin.db'}")
    init_db(engine)
    email = "admin@demo.lezdezhet.test"
    with Session(engine) as db:
        assert not db.query(User).filter_by(email=email).first()
        legacy = auth.create_administrator(db, "Legacy", email, DEMO_PASSWORD)
        token = auth.issue_session(db, legacy)
        owner = auth.register_passenger(db, "Owner", "owner@example.test", DEMO_PASSWORD)
        old = auth.issue_session(db, owner)
        import pytest
        with pytest.raises(ValueError):
            auth.promote_google(db, owner.email)
        db.add(AccountProfile(user_id=owner.id, verified=True, google_sub="123"))
        db.flush()
        auth.promote_google(db, owner.email)
        db.commit()
        assert not auth.session_user(db, old)
        assert not auth.sign_in(db, owner.email, DEMO_PASSWORD)
        monkeypatch.setenv("GOOGLE_CLIENT_ID", "test")
        monkeypatch.setattr(accounts, "google_claims", lambda *_: dict(
            email=owner.email, sub="123", email_verified=True))
        fresh = accounts.google_login(db, "mock")
        assert auth.session_user(db, fresh).role == "ADMIN"
    monkeypatch.setenv("LEZDEZHET_DEMO_SEED", "0")
    init_db(engine)
    init_db(engine)
    with Session(engine) as db:
        assert not auth.session_user(db, token)
        assert not auth.sign_in(db, email, DEMO_PASSWORD)
        assert db.get(UserCredential, db.query(User).filter_by(email=email).one().id).suspended
        assert auth.session_user(db, fresh).role == "ADMIN"
