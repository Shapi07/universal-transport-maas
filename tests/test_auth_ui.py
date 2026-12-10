"""Exercise account and role changes through the Streamlit entry point."""

from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from streamlit.testing.v1 import AppTest

from app import database
from app.config import UserRole
from app.models import UserCredential
from app.services.auth import create_administrator, session_user, update_account


APP = Path(__file__).resolve().parents[1] / "app" / "main.py"
PASSWORD = "local-test-password"


@pytest.fixture
def account_db(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'auth.db').as_posix()}")
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine, autoflush=False))
    database.init_db()
    database.seed_db()
    with database.get_db_context() as db:
        create_administrator(db, "Test Admin", "test-admin@example.com", PASSWORD)
    yield
    engine.dispose()


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception, [error.message for error in app.exception]


def login(app, email, password=PASSWORD):
    app.text_input[0].set_value(email)
    app.text_input[1].set_value(password)
    click(app, "Sign in")


def test_registration_sign_in_role_change_suspension_and_sign_out(account_db):
    passenger = AppTest.from_file(str(APP), default_timeout=20).run()
    passenger.text_input[2].set_value("Test Passenger")
    passenger.text_input[3].set_value("PASSENGER@example.com")
    passenger.text_input[4].set_value(PASSWORD)
    click(passenger, "Create passenger account")
    assert passenger.success
    login(passenger, "passenger@example.com", "incorrect-password")
    assert passenger.error
    login(passenger, "passenger@example.com")
    assert passenger.sidebar.caption[0].value == "PASSENGER"
    passenger_token = passenger.session_state["auth_token"]

    with database.get_db_context() as db:
        user = session_user(db, passenger_token)
        credential = db.get(UserCredential, user.id)
        assert credential.password_hash.startswith("$argon2id$")
        with pytest.raises(PermissionError):
            update_account(db, passenger_token, user.id, UserRole.OPERATOR, False)

    admin = AppTest.from_file(str(APP), default_timeout=20).run()
    login(admin, "test-admin@example.com")
    assert admin.sidebar.caption[0].value == "ADMIN"
    role = next(select for select in admin.selectbox if select.label == "Role")
    role.select(UserRole.OPERATOR)
    click(admin, "Save account changes")
    passenger.run()
    assert not passenger.exception and passenger.info
    login(passenger, "passenger@example.com")
    assert passenger.sidebar.caption[0].value == "OPERATOR"

    next(checkbox for checkbox in admin.checkbox if checkbox.label == "Suspended").check()
    click(admin, "Save account changes")
    passenger.run()
    assert not passenger.exception and passenger.info
    login(passenger, "passenger@example.com")
    assert passenger.error

    admin_token = admin.session_state["auth_token"]
    click(admin, "Sign out")
    with database.get_db_context() as db:
        assert session_user(db, admin_token) is None
