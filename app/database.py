"""Database Connection, Session Management, and Data Seeding.

Sets up SQLite or PostgreSQL with thread-safety, transaction context managers,
table creation, and safe idempotent initial data seeding.
"""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import os
import json
from typing import Generator, Optional
from sqlalchemy import create_engine, text, make_url
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import (
    UserRole,
    settings,
)
from app.models import (
    Base, Booking, AuditLog, OperatorSegmentGrant, RouteSegment,
    SegmentCapacity, User, UserCredential,
)

# ==============================================================================
# Engine and Session Configuration
# ==============================================================================

def build_engine(uri: str) -> Engine:
    url = make_url(uri)
    if url.drivername in ("postgres", "postgresql", "postgresql+psycopg"):
        url = url.set(drivername="postgresql+psycopg")
        if url.host and url.host not in ("localhost", "127.0.0.1", "::1"):
            if url.query.get("sslmode") not in ("verify-full", "verify-ca"):
                url = url.update_query_dict({"sslmode": "require"})
        return create_engine(url, pool_pre_ping=True, pool_size=4, max_overflow=2,
                             hide_parameters=True, connect_args={"prepare_threshold": None, "connect_timeout": 12})
    return create_engine(url, connect_args={"check_same_thread": False} if url.drivername.startswith("sqlite") else {})


engine = build_engine(settings.database_url)

SessionLocal: sessionmaker = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


# ==============================================================================
# Session Context Managers & Generators
# ==============================================================================

@contextmanager
def get_db_context() -> Generator[Session, None, None]:
    """Context manager for atomic transaction handling.

    Yields an active database session, automatically committing on successful
    exit, rolling back on unhandled exceptions, and ensuring the session is closed.
    """
    db: Session = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_db() -> Generator[Session, None, None]:
    """FastAPI-compatible session generator for dependency injection."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==============================================================================
# Database Initialization & Idempotent Seeding
# ==============================================================================

def migrate_booking_segments(db: Session) -> None:
    """Additive legacy backfill; fail atomically rather than discard broken legs."""
    from app.models import BookingSegment
    for booking in db.query(Booking).filter(~Booking.legs.any()):
        ids = json.loads(booking.segments_json)
        if not isinstance(ids, list) or not ids or any(type(key) is not int for key in ids) or len(set(ids)) != len(ids):
            raise ValueError(f"Booking {booking.id}: invalid legacy itinerary; migration aborted.")
        for order, key in enumerate(ids):
            route = db.get(RouteSegment, key)
            if route is None:
                raise ValueError(f"Booking {booking.id}: missing route {key}; migration aborted.")
            booking.legs.append(BookingSegment(route_segment=route, segment_order=order,
                scheduled_pickup_time=route.departure_time, segment_status=booking.status.lower()))
    db.flush()


def init_db(bind_engine: Optional[Engine] = None) -> None:
    target_engine = bind_engine or engine
    with Session(target_engine) as db:
        if target_engine.dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(310001)"))
        Base.metadata.create_all(bind=db.connection())
        from app.services.city import seed_city
        seed_city(db)
        migrate_booking_segments(db)
        from app.services.auth import retire_demo_admin
        retire_demo_admin(db)
        if os.getenv("LEZDEZHET_DEMO_SEED", "1") == "1":
            _execute_seed(db)
        db.commit()


DEMO_ACCOUNTS = {
    "passenger": ("Demo Passenger", UserRole.PASSENGER.value),
    "driver": ("Demo Driver", UserRole.DRIVER.value),
    "operator": ("Demo Operator", UserRole.OPERATOR.value),
}
DEMO_PASSWORD = "LezdeZheT-demo-2026!"


def seed_db(db: Optional[Session] = None, force: bool = False) -> None:
    if force:
        raise ValueError("Destructive reseeding is disabled; seed_db() repairs missing demo data.")
    if db is None:
        with get_db_context() as session:
            _execute_seed(session)
    else:
        _execute_seed(db)
        db.commit()


def _execute_seed(session: Session) -> None:
    from app.services.auth import PASSWORDS
    from app.timeutils import AKTOBE_TZ
    accounts = {}
    for key, (name, role) in DEMO_ACCOUNTS.items():
        email = f"{key}@demo.lezdezhet.test"
        user = session.query(User).filter_by(email=email).one_or_none()
        if user is None:
            user = User(name=name, email=email, role=role)
            session.add(user)
            session.flush()
            session.add(UserCredential(user_id=user.id, password_hash=PASSWORDS.hash(DEMO_PASSWORD)))
        elif session.get(UserCredential, user.id) is None:
            # Existing non-demo users must never be promoted by seeding.
            if user.name != name or user.role != role:
                raise ValueError("Demo account email conflicts with an existing account.")
            session.add(UserCredential(user_id=user.id, password_hash=PASSWORDS.hash(DEMO_PASSWORD)))
        accounts[key] = user
    base = (datetime.now(AKTOBE_TZ).replace(hour=8, minute=0, second=0, microsecond=0)
            + timedelta(days=1)).astimezone(timezone.utc).replace(tzinfo=None)
    routes = [
        ("Demo bus to Aktobe Station", "BUS", "Central Market", "Aktobe Station", 0, 30, 120),
        ("Demo suburban rail KZ-R2", "TRAIN", "Aktobe Station", "Aktobe-2", 40, 75, 330),
        ("Demo taxi to 11th Microdistrict", "TAXI", "Aktobe-2", "11th Microdistrict", 85, 110, 400),
        ("Demo bus from Batys-2", "BUS", "Batys-2", "Aktobe Station", 10, 35, 120),
        ("Demo bus to Abulkhair Khan Avenue", "BUS", "Aktobe Station", "Abulkhair Khan Avenue", 45, 85, 120),
        ("Demo taxi to Aktobe Airport", "TAXI", "Abulkhair Khan Avenue", "Aktobe Airport", 95, 115, 600),
    ]
    for name, mode, origin, destination, dep, arr, price in routes:
        route = session.query(RouteSegment).filter(
            RouteSegment.route_name == name, RouteSegment.departure_time > datetime.utcnow()
        ).order_by(RouteSegment.departure_time).first()
        if route is None:
            route = RouteSegment(route_name=name, transport_type=mode,
                operator_name=f"Aktobe {'Rail' if mode == 'TRAIN' else mode.title()} Demo",
                origin=origin, destination=destination, departure_time=base+timedelta(minutes=dep),
                arrival_time=base+timedelta(minutes=arr), price=price, status="ON_TIME", delay_minutes=0)
            session.add(route)
            session.flush()
        if session.get(SegmentCapacity, route.id) is None:
            session.add(SegmentCapacity(segment_id=route.id, seats={"BUS":35,"TRAIN":120,"TAXI":4}[mode]))
        operator = accounts["operator"]
        managed = session.query(AuditLog.id).filter_by(action="departure_assignments_changed", target_type="user", target_id=operator.id).first()
        if not managed and operator.role == UserRole.OPERATOR.value and session.get(OperatorSegmentGrant, (operator.id, route.id)) is None:
            session.add(OperatorSegmentGrant(user_id=operator.id, segment_id=route.id))
    session.flush()
