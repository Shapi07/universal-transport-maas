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
        target_id = user.id
        credential = db.get(UserCredential, user.id)
        assert credential.password_hash.startswith("$argon2id$")
        with pytest.raises(PermissionError):
            update_account(db, passenger_token, user.id, UserRole.OPERATOR, False)

    admin = AppTest.from_file(str(APP), default_timeout=20).run()
    login(admin, "test-admin@example.com")
    assert admin.sidebar.caption[0].value == "ADMIN"
    next(select for select in admin.selectbox if select.label == "Account").select(target_id).run()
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
        from app.models import AuditLog
        actions = {log.action for log in db.query(AuditLog)}
        assert {"role_changed", "suspension_changed"} <= actions


def test_passenger_confirms_payment_then_cancels_from_my_passes(account_db):
    from app.models import Booking, BookingSettlement
    from app.services.auth import register_passenger

    with database.get_db_context() as db:
        user_id = register_passenger(db, "Trip Tester", "trip@example.com", PASSWORD).id
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    login(app, "trip@example.com")

    book_label = next(button.label for button in app.button if button.label.startswith("Book trip"))
    click(app, book_label)
    with database.get_db_context() as db:
        assert db.query(Booking).filter_by(user_id=user_id).count() == 0
    click(app, "Confirm simulated payment")
    assert app.success
    with database.get_db_context() as db:
        booking = db.query(Booking).filter_by(user_id=user_id).one()
        assert len(booking.segment_ids) == 3
        assert booking.qr_code_payload.startswith("LEZDEZHET:")
        assert db.get(BookingSettlement, booking.id).paid_cents == 85000
    click(app, "Confirm cancellation")
    assert any("Booking cancelled" in message.value for message in app.success)
    with database.get_db_context() as db:
        booking = db.query(Booking).filter_by(user_id=user_id).one()
        assert booking.status == "cancelled"
        assert db.get(BookingSettlement, booking.id).refund_cents is not None


def test_passenger_language_switch_localizes_route_and_survives_sign_out(account_db):
    from app.services.auth import register_passenger

    with database.get_db_context() as db:
        register_passenger(db, "Language Tester", "locale@example.test", PASSWORD)
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    login(app, "locale@example.test")

    app.toggle(key="high_contrast").set_value(True).run()
    app.selectbox(key="p_sort").select("price").run()
    app.selectbox(key="language").select("kk").run()
    assert not app.exception
    assert app.selectbox(key="p_origin").label == "Қайдан"
    assert "Орталық базар" in app.selectbox(key="p_origin").options
    assert any(button.label.startswith("Сапарды брондау") and "850,00 ₸" in button.label
               for button in app.button)

    app.selectbox(key="language").select("ru").run()
    assert not app.exception
    assert app.session_state["p_sort"] == "price"
    assert app.session_state["high_contrast"] is True
    assert app.selectbox(key="p_destination").label == "Куда"
    assert "11-й микрорайон" in app.selectbox(key="p_destination").options
    click(app, "Выйти")
    assert app.selectbox(key="language").value == "ru"
    assert app.session_state["high_contrast"] is True
    assert any(button.label == "Войти" for button in app.button)


def test_recovery_badge_and_operator_scoped_ui(account_db):
    from app.database import DEMO_PASSWORD
    from app.models import User, RouteSegment, Booking, AuditLog
    from app.services.auth import sign_in
    from app.services.booking import create_passenger_booking, set_operator_segments
    from app.services.disruption_engine import handle_segment_delay

    with database.get_db_context() as db:
        passenger = db.query(User).filter_by(email="passenger@demo.lezdezhet.test").one()
        operator = db.query(User).filter_by(email="operator@demo.lezdezhet.test").one()
        routes = db.query(RouteSegment).order_by(RouteSegment.id).all()
        booking_id = create_passenger_booking(db, passenger.id, [r.id for r in routes[:3]]).id
        token = sign_in(db, "testadmin@demo.lezdezhet.test", DEMO_PASSWORD)
        set_operator_segments(db, token, operator.id, [routes[0].id])
        handle_segment_delay(db, routes[0].id, 25, token=token)
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    login(app, "passenger@demo.lezdezhet.test", DEMO_PASSWORD)
    assert any("0 KZT" in message.value for message in app.success)
    assert any("assistance required" in message.value for message in app.warning)
    operator_app = AppTest.from_file(str(APP), default_timeout=30).run()
    login(operator_app, "operator@demo.lezdezhet.test", DEMO_PASSWORD)
    assert len(operator_app.selectbox(key="fare_route").options) == 1
    assert len(operator_app.selectbox(key="delay_route").options) == 1
    admin = AppTest.from_file(str(APP), default_timeout=30).run()
    login(admin, "testadmin@demo.lezdezhet.test", DEMO_PASSWORD)
    click(admin, "🚀 Trigger Live Disruption Simulation")
    assert any("require assistance" in message.value for message in admin.warning)
    click(admin, "Force full simulated refund")
    with database.get_db_context() as db:
        assert db.get(Booking, booking_id).status == "cancelled"
        assert db.query(AuditLog).filter_by(action="forced_refund", target_id=booking_id).one()


def test_driver_dashboard(account_db):
    app = AppTest.from_file(str(APP), default_timeout=20).run()
    login(app, "driver@demo.lezdezhet.test", database.DEMO_PASSWORD)
    assert app.metric[0].value == "0 ₸"
    assert any("Waiting for taxi" in message.value for message in app.info)
