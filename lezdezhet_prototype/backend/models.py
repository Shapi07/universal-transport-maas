"""SQLAlchemy ORM models for LezdeZheT MaaS platform."""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from .database import Base


class User(Base):
    """User entity: Passengers, Operators, and Admins."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    role = Column(String, nullable=False)  # "Passenger", "Operator", "Admin"
    name = Column(String, nullable=True)

    # Relationships
    bookings = relationship("Booking", back_populates="user", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}', role='{self.role}')>"


class Booking(Base):
    """Single Journey Pass entity for multimodal MaaS trips."""
    __tablename__ = "bookings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String, default="Active", nullable=False)  # "Active", "Completed", "Cancelled"
    total_price = Column(Float, nullable=False, default=0.0)
    qr_hash = Column(String, unique=True, index=True, nullable=False)

    # Additional metadata for display and audit
    booking_reference = Column(String, unique=True, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="bookings")
    segments = relationship(
        "Route_Segment",
        back_populates="booking",
        cascade="all, delete-orphan",
        order_by="Route_Segment.departure_time",
    )

    def __repr__(self):
        return f"<Booking(id={self.id}, user_id={self.user_id}, status='{self.status}', total_price={self.total_price})>"


class Route_Segment(Base):
    """Leg/segment of a multimodal journey (Train, Bus, Taxi, CarShare)."""
    __tablename__ = "route_segments"

    id = Column(Integer, primary_key=True, index=True)
    booking_id = Column(Integer, ForeignKey("bookings.id"), nullable=True, index=True)
    transport_type = Column(String, nullable=False)  # "Train", "Bus", "Taxi", "CarShare"
    departure_time = Column(DateTime, nullable=False)
    arrival_time = Column(DateTime, nullable=False)
    price = Column(Float, nullable=False, default=0.0)
    status = Column(String, default="Scheduled", nullable=False)  # "Scheduled", "Delayed", "Rescheduled"

    # Contextual metadata for realistic MaaS display
    origin = Column(String, nullable=False, default="Origin")
    destination = Column(String, nullable=False, default="Destination")
    vehicle_info = Column(String, nullable=True)  # e.g., "Talgo #702", "EcoCab #42", "VW Polo #KZ-774"

    # Relationships
    booking = relationship("Booking", back_populates="segments")
    disruptions = relationship("Disruption_Log", back_populates="segment", cascade="all, delete-orphan")

    def __repr__(self):
        return (
            f"<Route_Segment(id={self.id}, type='{self.transport_type}', "
            f"dep='{self.departure_time}', arr='{self.arrival_time}', status='{self.status}')>"
        )


class Disruption_Log(Base):
    """Audit record for transit delays and schedule perturbations."""
    __tablename__ = "disruption_logs"

    id = Column(Integer, primary_key=True, index=True)
    segment_id = Column(Integer, ForeignKey("route_segments.id"), nullable=False, index=True)
    delay_minutes = Column(Integer, nullable=False)
    reason = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    segment = relationship("Route_Segment", back_populates="disruptions")

    def __repr__(self):
        return f"<Disruption_Log(id={self.id}, segment_id={self.segment_id}, delay={self.delay_minutes}m, reason='{self.reason}')>"


# Aliases for PEP8 naming compatibility
RouteSegment = Route_Segment
DisruptionLog = Disruption_Log
