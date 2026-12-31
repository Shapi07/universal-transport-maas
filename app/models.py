"""SQLAlchemy ORM Data Models.

Defines database entities for Users, Multimodal Route Segments, Bookings,
and Disruption Audit Logs in the Universal Public Transport Booking System (MaaS).
"""

from datetime import datetime
import json
import sqlite3
from sqlalchemy import event
from sqlalchemy.engine import Engine
from typing import Any, Dict, List, Optional
from sqlalchemy import (
    Column,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Index,
    CheckConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

from app.config import BookingStatus, SegmentStatus, TransportMode, UserRole

@event.listens_for(Engine, "connect")
def _sqlite_foreign_keys(connection, _):
    if isinstance(connection, sqlite3.Connection):
        connection.execute("PRAGMA foreign_keys=ON")


Base = declarative_base()


class User(Base):
    """System user entity representing Passengers, Transport Operators, or Admins."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(100), nullable=False)
    email = Column(String(120), unique=True, nullable=False, index=True)
    role = Column(String(20), nullable=False, default=UserRole.PASSENGER.value)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    bookings = relationship(
        "Booking",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def to_dict(self) -> Dict[str, Any]:
        """Serializes user model to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return f"<User id={self.id} name='{self.name}' role='{self.role}'>"


class UserCredential(Base):
    __tablename__ = "user_credentials"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    password_hash = Column(Text, nullable=False)
    suspended = Column(Boolean, nullable=False, default=False)


class FavoritePlace(Base):
    __tablename__ = "favorite_places"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    kind = Column(String(4), primary_key=True)
    name = Column(String(120), nullable=False)
    longitude = Column(Float)
    latitude = Column(Float)
    __table_args__ = (CheckConstraint("kind IN ('home','work')"),)


class AccountProfile(Base):
    __tablename__ = "account_profiles"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    avatar = Column(String(16), nullable=False, default="person")
    verified = Column(Boolean, nullable=False, default=False)
    google_sub = Column(String(255), unique=True)


class EmailChallenge(Base):
    __tablename__ = "email_challenges"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    purpose = Column(String(10), primary_key=True)
    digest = Column(String(64), nullable=False)
    expires = Column(Integer, nullable=False)


class LastLogin(Base):
    __tablename__ = "last_logins"
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    logged_at = Column(DateTime, nullable=False)


class UserSession(Base):
    __tablename__ = "user_sessions"

    token_digest = Column(String(64), primary_key=True)
    user_id = Column(Integer, ForeignKey("user_credentials.user_id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at = Column(Integer, nullable=False)


class RouteSegment(Base):
    """An individual journey leg (Bus route, Train service, or Taxi connection)."""

    __tablename__ = "route_segments"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    transport_type = Column(String(20), nullable=False, index=True)  # BUS, TRAIN, TAXI
    route_name = Column(String(120), nullable=False, index=True)      # e.g., "Metro Rail Line 1", "City Bus Route 42"
    operator_name = Column(String(100), nullable=False)              # e.g., "Metro Transit Authority", "SwiftCab Fleet"
    origin = Column(String(120), nullable=False, index=True)
    destination = Column(String(120), nullable=False, index=True)
    departure_time = Column(DateTime, nullable=False, index=True)
    arrival_time = Column(DateTime, nullable=False)
    price = Column(Float, nullable=False, default=0.0)
    status = Column(String(20), nullable=False, default=SegmentStatus.ON_TIME.value)  # ON_TIME, DELAYED, CANCELLED
    delay_minutes = Column(Integer, nullable=False, default=0)

    # Relationships
    disruption_logs = relationship(
        "DisruptionLog",
        back_populates="segment",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def duration_minutes(self) -> int:
        """Returns journey segment duration in minutes."""
        if self.arrival_time and self.departure_time:
            delta = self.arrival_time - self.departure_time
            return max(0, int(delta.total_seconds() // 60))
        return 0

    @property
    def segment_code(self) -> str:
        """Convenience identifier for display (e.g. TRN-1, BUS-2, TXI-3)."""
        mode_prefix = {
            TransportMode.BUS.value: "BUS",
            TransportMode.TRAIN.value: "TRN",
            TransportMode.TAXI.value: "TXI",
        }.get(str(self.transport_type).upper(), "SEG")
        return f"{mode_prefix}-{self.id}"

    @property
    def platform_or_vehicle(self) -> str:
        """Convenience identifier for platform or vehicle display."""
        return self.route_name

    def to_dict(self) -> Dict[str, Any]:
        """Serializes route segment model to dictionary."""
        return {
            "id": self.id,
            "transport_type": self.transport_type,
            "route_name": self.route_name,
            "operator_name": self.operator_name,
            "origin": self.origin,
            "destination": self.destination,
            "departure_time": self.departure_time.isoformat() if self.departure_time else None,
            "arrival_time": self.arrival_time.isoformat() if self.arrival_time else None,
            "duration_minutes": self.duration_minutes,
            "price": self.price,
            "status": self.status,
            "delay_minutes": self.delay_minutes,
        }

    def __repr__(self) -> str:
        return (
            f"<RouteSegment id={self.id} type='{self.transport_type}' "
            f"name='{self.route_name}' {self.origin}->{self.destination} status='{self.status}'>"
        )


class Booking(Base):
    """Multimodal journey pass uniting multiple route segments under a single booking."""

    __tablename__ = "bookings"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    total_price = Column(Float, nullable=False, default=0.0)
    status = Column(
        String(20),
        nullable=False,
        default=BookingStatus.CONFIRMED.value,
    )  # CONFIRMED, RESCHEDULED, CANCELLED
    qr_code_payload = Column(Text, nullable=False)
    segments_json = Column(Text, nullable=False, default="[]")  # Legacy migration input only.
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )

    # Relationships
    user = relationship("User", back_populates="bookings")
    legs = relationship("BookingSegment", back_populates="booking", order_by="BookingSegment.segment_order",
                        cascade="all, delete-orphan")

    @property
    def segment_ids(self) -> List[int]:
        """Ordered route IDs from relational booking legs."""
        return [leg.route_segment_id for leg in self.legs]

    # Backward compatibility properties
    @property
    def qr_code_str(self) -> str:
        """Alias for qr_code_payload."""
        return self.qr_code_payload

    @qr_code_str.setter
    def qr_code_str(self, val: str) -> None:
        self.qr_code_payload = val

    @property
    def route_ids_json(self) -> str:
        """Legacy response format, derived from relational legs."""
        return json.dumps(self.segment_ids)

    @property
    def booking_reference(self) -> str:
        """Formatted booking reference identifier."""
        return f"MAAS-{self.created_at.year}-{self.id:04d}"

    def to_dict(self) -> Dict[str, Any]:
        """Serializes booking model to dictionary."""
        return {
            "id": self.id,
            "booking_reference": self.booking_reference,
            "user_id": self.user_id,
            "total_price": self.total_price,
            "status": self.status,
            "qr_code_payload": self.qr_code_payload,
            "segment_ids": self.segment_ids,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return f"<Booking id={self.id} user_id={self.user_id} total=${self.total_price:.2f} status='{self.status}'>"


class ConnectionReceipt(Base):
    __tablename__ = "connection_receipts"
    booking_id = Column(ForeignKey("bookings.id", ondelete="CASCADE"), primary_key=True)
    digest = Column(String(64), nullable=False)


class Benefit(Base):
    __tablename__ = "benefits"
    __table_args__ = (CheckConstraint("tier IN ('student','social')"),
                      CheckConstraint("status IN ('pending','approved','rejected','revoked')"))
    user_id = Column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    revision = Column(Integer, nullable=False)
    __mapper_args__ = {"version_id_col": revision}
    tier = Column(String(16), nullable=False)
    status = Column(String(16), nullable=False)
    requested_at = Column(DateTime, nullable=False)
    expires_at = Column(DateTime)

    def state(self):
        if self.status == "approved" and (not self.expires_at or self.expires_at <= datetime.utcnow()):
            return "expired"
        return self.status


class BookingDiscount(Base):
    __tablename__ = "booking_discounts"
    __table_args__ = (CheckConstraint("saved_cents > 0"),
                      CheckConstraint("tier IN ('student', 'social')"))
    booking_id = Column(ForeignKey("bookings.id", ondelete="CASCADE"), primary_key=True)
    tier = Column(String(16), nullable=False)
    saved_cents = Column(Integer, nullable=False)


class WalletEntry(Base):
    __tablename__ = "wallet_entries"
    __table_args__ = (
        UniqueConstraint("user_id", "request_id"),
        UniqueConstraint("booking_id", "kind"),
        Index("ix_wallet_user_history", "user_id", "id"),
        CheckConstraint(
            "(kind = 'topup' AND amount_cents > 0 AND request_id IS NOT NULL AND booking_id IS NULL) OR "
            "(kind = 'payment' AND amount_cents <= 0 AND request_id IS NULL AND booking_id IS NOT NULL) OR "
            "(kind = 'refund' AND amount_cents >= 0 AND request_id IS NULL AND booking_id IS NOT NULL)"
        ),
    )
    id = Column(Integer, primary_key=True)
    user_id = Column(ForeignKey("users.id"), nullable=False)
    booking_id = Column(ForeignKey("bookings.id"))
    request_id = Column(String(36))
    kind = Column(String(12), nullable=False)
    amount_cents = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class LegPayment(Base):
    """Original paid fare per leg, including any discount."""
    __tablename__ = "leg_payments"
    __table_args__ = (CheckConstraint("amount_cents >= 0"),)
    segment_link_id = Column(Integer, ForeignKey("booking_segments.segment_link_id", ondelete="CASCADE"),
                             primary_key=True)
    amount_cents = Column(Integer, nullable=False)


class BookingSettlement(Base):
    """Simulated payment receipt associated with a confirmed booking."""

    __tablename__ = "booking_settlements"

    booking_id = Column(Integer, ForeignKey("bookings.id", ondelete="CASCADE"), primary_key=True)
    checkout_id = Column(String(36), unique=True, nullable=False)
    paid_cents = Column(Integer, nullable=False)
    refund_cents = Column(Integer, nullable=True)


class BookingSegment(Base):
    __tablename__ = "booking_segments"
    __table_args__ = (
        UniqueConstraint("booking_id", "segment_order"),
        UniqueConstraint("booking_id", "route_segment_id"),
        CheckConstraint("segment_order >= 0"),
    )
    segment_link_id = Column(Integer, primary_key=True)
    booking_id = Column(Integer, ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True)
    route_segment_id = Column(Integer, ForeignKey("route_segments.id", ondelete="RESTRICT"), nullable=False, index=True)
    segment_order = Column(Integer, nullable=False)
    scheduled_pickup_time = Column(DateTime, nullable=False)
    segment_status = Column(String(30), nullable=False, default="confirmed")
    booking = relationship("Booking", back_populates="legs")
    route_segment = relationship("RouteSegment")

    @property
    def arrival_time(self):
        return self.scheduled_pickup_time + (self.route_segment.arrival_time - self.route_segment.departure_time)


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notification_inbox", "user_id", "role", "available_at", "id"),)

    id = Column(Integer, primary_key=True)
    user_id = Column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    booking_id = Column(ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(20), nullable=False)
    kind = Column(String(24), nullable=False)
    detail = Column(String(64), nullable=False, default="")
    available_at = Column(DateTime, nullable=False)
    read_at = Column(DateTime)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    action = Column(String(60), nullable=False)
    target_type = Column(String(40), nullable=False)
    target_id = Column(Integer, nullable=False)
    details = Column(Text, nullable=False, default="")
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)


class SegmentCapacity(Base):
    __tablename__ = "segment_capacities"

    segment_id = Column(Integer, ForeignKey("route_segments.id", ondelete="CASCADE"), primary_key=True)
    seats = Column(Integer, nullable=False)


class OperatorSegmentGrant(Base):
    __tablename__ = "operator_segment_grants"

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    segment_id = Column(Integer, ForeignKey("route_segments.id", ondelete="CASCADE"), primary_key=True)


class DisruptionLog(Base):
    """Audit record capturing transit delay events and affected multimodal bookings."""

    __tablename__ = "disruption_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    segment_id = Column(
        Integer,
        ForeignKey("route_segments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    delay_minutes = Column(Integer, nullable=False)
    reason = Column(String(255), nullable=False)
    affected_bookings_count = Column(Integer, nullable=False, default=0)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Relationships
    segment = relationship("RouteSegment", back_populates="disruption_logs")

    @property
    def impacted_bookings_count(self) -> int:
        """Alias for affected_bookings_count for backwards compatibility."""
        return self.affected_bookings_count

    @impacted_bookings_count.setter
    def impacted_bookings_count(self, val: int) -> None:
        self.affected_bookings_count = val

    def to_dict(self) -> Dict[str, Any]:
        """Serializes disruption log model to dictionary."""
        return {
            "id": self.id,
            "segment_id": self.segment_id,
            "delay_minutes": self.delay_minutes,
            "reason": self.reason,
            "affected_bookings_count": self.affected_bookings_count,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }

    def __repr__(self) -> str:
        return (
            f"<DisruptionLog id={self.id} segment_id={self.segment_id} "
            f"delay=+{self.delay_minutes}m affected={self.affected_bookings_count}>"
        )


class Stop(Base):
    __tablename__ = "city_stops"
    id = Column(Integer, primary_key=True)
    name = Column(String(120), unique=True, nullable=False)


class Route(Base):
    __tablename__ = "city_routes"
    number = Column(String(12), primary_key=True)
    source = Column(Text, nullable=False)
    checked = Column(String(10), nullable=False)


class RouteStop(Base):
    __tablename__ = "city_route_stops"
    number = Column(ForeignKey("city_routes.number"), primary_key=True)
    position = Column(Integer, primary_key=True)
    stop_id = Column(ForeignKey("city_stops.id"), nullable=False)


class Fare(Base):
    __tablename__ = "city_fares"
    number = Column(ForeignKey("city_routes.number"), primary_key=True)
    estimate_kzt = Column(Integer, nullable=False)
    source = Column(Text, nullable=False)


class Trip(Base):
    __tablename__ = "city_trips"
    id = Column(Integer, primary_key=True)
    number = Column(ForeignKey("city_routes.number"), nullable=False)
    source = Column(Text, nullable=False)


class StopTime(Base):
    __tablename__ = "city_stop_times"
    trip_id = Column(ForeignKey("city_trips.id"), primary_key=True)
    position = Column(Integer, primary_key=True)
    stop_id = Column(ForeignKey("city_stops.id"), nullable=False)
    departure_time = Column(DateTime, nullable=False)


class TaxiRide(Base):
    __tablename__ = "taxi_rides"
    segment_id = Column(ForeignKey("route_segments.id"), primary_key=True)
    digest = Column(String(64), nullable=False)


class CarRental(Base):
    __tablename__ = "car_rentals"
    segment_id = Column(Integer, ForeignKey("route_segments.id", ondelete="CASCADE"), primary_key=True)
    car_id = Column(String(16), nullable=False)
    active_car = Column(String(16), unique=True)
    state = Column(String(16), nullable=False)
    expires_at = Column(DateTime, nullable=False)


class NannyDriver(Base):
    __tablename__ = "nanny_drivers"
    user_id = Column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)


class NannyPin(Base):
    __tablename__ = "nanny_pins"
    segment_id = Column(Integer, ForeignKey("nanny_rides.segment_id", ondelete="CASCADE"), primary_key=True)
    code = Column(String(6), nullable=False)
    failures = Column(Integer, nullable=False, default=0)
    blocked_until = Column(DateTime)


class NannyRide(Base):
    __tablename__ = "nanny_rides"
    segment_id = Column(Integer, ForeignKey("taxi_dispatch.segment_id", ondelete="CASCADE"), primary_key=True)


class TaxiDispatch(Base):
    __tablename__ = "taxi_dispatch"
    segment_id = Column(ForeignKey("taxi_pickups.segment_id"), primary_key=True)
    driver_id = Column(ForeignKey("users.id"), index=True)
    state = Column(String(20), nullable=False, default="waiting")
    km = Column(Float, nullable=False)
    end_lon = Column(Float, nullable=False)
    end_lat = Column(Float, nullable=False)
    completed_at = Column(DateTime)


class DriverPause(Base):
    __tablename__ = "driver_pauses"
    user_id = Column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)


class TaxiPreferences(Base):
    __tablename__ = "taxi_preferences"
    segment_id = Column(Integer, ForeignKey("taxi_dispatch.segment_id", ondelete="CASCADE"), primary_key=True)
    codes = Column(String(64), nullable=False)


class RideReview(Base):
    __tablename__ = "ride_reviews"
    __table_args__ = (CheckConstraint("stars BETWEEN 1 AND 5"),)

    booking_id = Column(ForeignKey("bookings.id", ondelete="CASCADE"), primary_key=True)
    driver_id = Column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    stars = Column(Integer, nullable=False)
    comment = Column(String(500), nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class TaxiTracking(Base):
    """One latest fix per dispatch, never a location history."""
    __tablename__ = "taxi_tracking"
    segment_id = Column(Integer, ForeignKey("taxi_dispatch.segment_id"), primary_key=True)
    dropoff_entrance = Column(String(20), nullable=False, default="")
    longitude = Column(Float)
    latitude = Column(Float)
    accuracy = Column(Float)
    updated_at = Column(DateTime)

    def clear_position(self):
        self.longitude = self.latitude = self.accuracy = self.updated_at = None


class TaxiPickup(Base):
    __tablename__ = "taxi_pickups"
    segment_id = Column(ForeignKey("taxi_rides.segment_id"), primary_key=True)
    longitude = Column(Float, nullable=False)
    latitude = Column(Float, nullable=False)
    entrance = Column(String(20), nullable=False)


class CityRide(Base):
    __tablename__ = "city_rides"
    __table_args__ = (UniqueConstraint("trip_id", "start_index", "end_index"),
                      CheckConstraint("end_index > start_index AND start_index >= 0"))
    segment_id = Column(ForeignKey("route_segments.id"), primary_key=True)
    trip_id = Column(ForeignKey("city_trips.id"), nullable=False)
    start_index = Column(Integer, nullable=False)
    end_index = Column(Integer, nullable=False)


class RideShare(Base):
    __tablename__ = "ride_shares"
    booking_id = Column(ForeignKey("bookings.id", ondelete="CASCADE"), primary_key=True)
    digest = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime, nullable=False)


class DriverVehicle(Base):
    __tablename__ = "driver_vehicles"
    driver_id = Column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    model = Column(String(50), nullable=False)
    color = Column(String(30), nullable=False)
    plate = Column(String(15), nullable=False)


class RideMessage(Base):
    __tablename__ = "ride_messages"
    __table_args__ = (
        UniqueConstraint("booking_id", "sender_id", "nonce"),
        Index("ix_ride_chat", "booking_id", "id"),
    )

    id = Column(Integer, primary_key=True)
    booking_id = Column(ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False)
    sender_id = Column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    nonce = Column(String(36), nullable=False)
    body = Column(String(500), nullable=False)
    sent_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    read_at = Column(DateTime)


class SupportTicket(Base):
    __tablename__ = "support_tickets"
    id = Column(Integer, primary_key=True)
    user_id = Column(ForeignKey("users.id"), nullable=False, index=True)
    booking_id = Column(ForeignKey("bookings.id"), index=True)
    category = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False, default="open")
    updated = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    refund_cents = Column(Integer)
    messages = relationship("SupportMessage", order_by="SupportMessage.id", lazy="selectin")


class SupportMessage(Base):
    __tablename__ = "support_messages"
    id = Column(Integer, primary_key=True)
    ticket_id = Column(ForeignKey("support_tickets.id"), nullable=False, index=True)
    admin = Column(Boolean, nullable=False)
    text = Column(String(1200), nullable=False)
    sent = Column(DateTime, nullable=False, default=datetime.utcnow)
