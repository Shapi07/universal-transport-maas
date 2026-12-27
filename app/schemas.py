"""Validated REST contracts; no credentials or ORM internals in responses."""
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from app.config import UserRole
from app.services.fares import FareTier

class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

class Login(Input):
    email: str = Field(max_length=120)
    password: str = Field(max_length=128)

class Registration(Login):
    name: str = Field(min_length=1, max_length=100)

class Checkout(Input):
    fare_tier: FareTier = "standard"
    segment_ids: list[int] = Field(min_length=1, max_length=3)
    checkout_id: str = Field(min_length=1, max_length=36)
    expected_total: float = Field(ge=0)
    heavy_luggage: bool = False
    reduced_mobility: bool = False

class DepartureEdit(Input):
    fare: float = Field(ge=0)
    capacity: int = Field(ge=1, strict=True)

class Delay(Input):
    delay_minutes: int = Field(ge=1, le=180)
    reason: str = Field(default="Technical disruption reported", max_length=255)
    cancelled: bool = False

class Validation(Input):
    payload: str = Field(max_length=128)

class AccountEdit(Input):
    role: UserRole
    suspended: bool

class Grants(Input):
    segment_ids: list[int] = Field(max_length=1000)

class View(BaseModel):
    model_config = ConfigDict(from_attributes=True)

class UserView(View):
    id: int
    name: str
    email: str
    role: str

class RouteView(View):
    id: int
    segment_code: str
    transport_type: str
    route_name: str
    operator_name: str
    origin: str
    destination: str
    departure_time: datetime
    arrival_time: datetime
    price: float
    status: str
    delay_minutes: int
    capacity: int = 0

class LegView(View):
    segment_link_id: int
    route_segment_id: int
    segment_order: int
    scheduled_pickup_time: datetime
    arrival_time: datetime
    segment_status: str
    route_segment: RouteView

class ReceiptView(View):
    paid_cents: int
    refund_cents: int | None

class PickupView(BaseModel):
    pos: tuple[float, float]
    entrance: str


class TaxiETA(BaseModel):
    target: str
    meters: int
    minutes: int
    source: str
    path: list[tuple[float, float]]


class DriverPosition(BaseModel):
    eta: TaxiETA | None
    pos: tuple[float, float]
    accuracy: float
    updated_at: str


class RideTracking(BaseModel):
    vehicle: dict[str,str] | None = None
    driver: str
    end: tuple[float, float]
    path: list[tuple[float, float]]
    position: DriverPosition | None


class ReviewInput(Input):
    stars: int = Field(strict=True, ge=1, le=5)
    comment: str = Field(default="", max_length=500)


class ReviewView(View):
    stars: int
    comment: str


class DriverRating(View):
    average: float | None
    count: int


class DiscountView(View):
    tier: FareTier
    saved_cents: int


class CarView(BaseModel):
    id: str
    state: str
    expires_at: datetime


class BookingView(View):
    car: CarView | None = None
    discount: DiscountView | None = None
    driver_rating: DriverRating | None = None
    review: ReviewView | None = None
    taxi_tracking: RideTracking | None = None
    dropoff_entrance: str | None = None
    nanny: bool = False
    taxi_preferences: list[str] = Field(default_factory=list)
    taxi_status: str | None = None
    taxi_pickup: PickupView | None = None
    id: int
    user_id: int
    booking_reference: str
    total_price: float
    status: str
    qr_code_payload: str
    created_at: datetime
    legs: list[LegView]
    receipt: ReceiptView | None = None
    passenger_name: str = ""
