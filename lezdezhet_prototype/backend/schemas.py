"""Pydantic v2 schemas for LezdeZheT MaaS API."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


# ==============================================================================
# User Schemas
# ==============================================================================
class UserBase(BaseModel):
    email: str
    role: str = Field(..., description="'Passenger', 'Operator', or 'Admin'")
    name: Optional[str] = None


class UserCreate(UserBase):
    pass


class UserResponse(UserBase):
    id: int
    model_config = ConfigDict(from_attributes=True)


# ==============================================================================
# Route Segment Schemas
# ==============================================================================
class RouteSegmentBase(BaseModel):
    transport_type: str = Field(..., description="'Train', 'Bus', 'Taxi', or 'CarShare'")
    departure_time: datetime
    arrival_time: datetime
    price: float
    status: str = "Scheduled"
    origin: str = "Origin"
    destination: str = "Destination"
    vehicle_info: Optional[str] = None


class RouteSegmentCreate(RouteSegmentBase):
    booking_id: Optional[int] = None


class RouteSegmentResponse(RouteSegmentBase):
    id: int
    booking_id: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)


# ==============================================================================
# Disruption Log Schemas
# ==============================================================================
class DisruptionLogBase(BaseModel):
    segment_id: int
    delay_minutes: int
    reason: str


class DisruptionLogCreate(DisruptionLogBase):
    pass


class DisruptionLogResponse(DisruptionLogBase):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ==============================================================================
# Booking Schemas
# ==============================================================================
class BookingBase(BaseModel):
    user_id: int
    status: str = "Active"
    total_price: float
    qr_hash: str
    booking_reference: Optional[str] = None


class BookingCreate(BaseModel):
    user_id: int
    segments: List[RouteSegmentBase]


class BookingResponse(BookingBase):
    id: int
    created_at: datetime
    segments: List[RouteSegmentResponse] = []
    user: Optional[UserResponse] = None
    model_config = ConfigDict(from_attributes=True)


# ==============================================================================
# Action / Request Schemas
# ==============================================================================
class DelayRequest(BaseModel):
    segment_id: int
    delay_minutes: int = Field(..., gt=0, description="Delay in minutes (must be > 0)")
    reason: str = Field(..., min_length=1, description="Reason for disruption")


class DelayResponse(BaseModel):
    success: bool
    message: str
    delay_minutes: int
    primary_segment: RouteSegmentResponse
    rescheduled_segments: List[RouteSegmentResponse]
    booking_id: Optional[int] = None
    booking_total_price: Optional[float] = None
    price_preserved: bool = True
    disruption_log_id: int


class CarShareUnlockRequest(BaseModel):
    segment_id: int
    qr_hash: str


class CarShareUnlockResponse(BaseModel):
    success: bool
    message: str
    vehicle_info: Optional[str] = None
    booking_reference: Optional[str] = None
