"""Single REST backend for the Streamlit client and MaaS services."""
from contextlib import asynccontextmanager
import os
from sqlalchemy import select, func
from uuid import UUID
from app.services import accounts, attempts, notifications, wallet, safety, chat, support
from fastapi.exceptions import RequestValidationError
from app.services.fares import FareTier, bus_price, fare_cents
from app.models import BookingSegment, BookingDiscount, Benefit, NannyDriver, NannyRide
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Literal

from fastapi import BackgroundTasks, Depends, FastAPI, Query, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session, selectinload

from app.database import get_db, init_db
from app.services.routing_engine import get_all_locations, find_multimodal_routes
from app.timeutils import local_time, AKTOBE_TZ, utc_from_local


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="LezdeZheT Search API", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def response_policy(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def reject_invalid_input(request, error):
    # Validation details can contain raw passwords, coordinates and QR payloads.
    return JSONResponse(status_code=422, content={"detail": "Invalid request data."})


class SearchQuery(BaseModel):
    fare_tier: FareTier = "standard"
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    origin: str = Field(min_length=1, max_length=120)
    destination: str = Field(min_length=1, max_length=120)
    departure_date: date
    departure_time: time = time(0)
    max_transfers: int = Field(default=2, ge=0, le=2)
    include_taxi: bool = True
    heavy_luggage: bool = False
    reduced_mobility: bool = False
    sort_by: Literal["duration", "price", "departure"] = "duration"

    @model_validator(mode="after")
    def check_trip(self):
        if self.origin.casefold() == self.destination.casefold():
            raise ValueError("Departure and destination must differ.")
        if self.departure_time.tzinfo is not None:
            raise ValueError("Enter local Aktobe time without a timezone suffix.")
        if self.departure_date < datetime.now(AKTOBE_TZ).date():
            raise ValueError("Departure date cannot be in the past.")
        if self.departure_date >= date.max:
            raise ValueError("Departure date is outside the supported range.")
        return self


class JourneyLeg(BaseModel):
    id: int
    transport_type: str
    origin: str
    destination: str
    departure_time: datetime
    arrival_time: datetime
    departure_str: str
    arrival_str: str
    price: float
    transfer_buffer_minutes: int
    minimum_transfer_minutes: int | None
    transfer_source: str | None
    platform_or_vehicle: str
    operator_name: str


class Journey(BaseModel):
    departure_str: str
    arrival_str: str
    segment_ids: list[int]
    origin: str
    destination: str
    departure_time: datetime
    arrival_time: datetime
    total_duration_minutes: int
    base_total: float
    total_price: float
    transfers_count: int
    modes: list[str]
    heavy_luggage: bool
    reduced_mobility: bool
    segments: list[JourneyLeg]


class SearchResponse(BaseModel):
    timezone: str = "Asia/Aqtobe"
    journeys: list[Journey]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/stops", response_model=list[str])
def stops(db: Annotated[Session, Depends(get_db)]):
    return get_all_locations(db)


@app.get("/api/routes", response_model=SearchResponse)
def routes(query: Annotated[SearchQuery, Query()], db: Annotated[Session, Depends(get_db)]):
    journeys = find_multimodal_routes(
        db, query.origin, query.destination,
        earliest_departure=max(datetime.utcnow(), utc_from_local(query.departure_date, query.departure_time)),
        latest_departure=utc_from_local(query.departure_date + timedelta(days=1), time(0)),
        allow_taxi_feeder=query.include_taxi, max_transfers=query.max_transfers,
        heavy_luggage=query.heavy_luggage, reduced_mobility=query.reduced_mobility, sort_by=query.sort_by,
    )
    # API timestamps include explicit UTC offsets; display strings remain Aktobe local time.
    for journey in journeys:
        journey["base_total"] = journey["total_price"]
        for leg in journey["segments"]:
            leg["price"] = fare_cents(leg["price"], leg["transport_type"], query.fare_tier) / 100
        journey["total_price"] = round(sum(leg["price"] for leg in journey["segments"]), 2)
        for item in [journey, *journey["segments"]]:
            for key in ("departure_time", "arrival_time"):
                item[key] = item[key].replace(tzinfo=timezone.utc)
    if query.sort_by == "price":
        journeys.sort(key=lambda row: row["total_price"])
    return {"journeys": journeys}


from app import schemas as dto
from app.config import UserRole
from app.models import FavoritePlace, User, UserCredential, RouteSegment, Booking, BookingSettlement, AuditLog
from app.services import cars, connections, rail, taxi, driver, auth, booking, operations, disruption_engine, timetable

security = HTTPBearer(auto_error=False)
DB = Annotated[Session, Depends(get_db)]

def authenticated(db: DB, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)]):
    token = credentials.credentials if credentials else None
    user = auth.session_user(db, token)
    if user is None:
        raise HTTPException(401, "Your session ended. Sign in again to continue.")
    return user, token

Identity = Annotated[tuple, Depends(authenticated)]

def require_role(identity, *roles):
    user, token = identity
    if user.role not in roles:
        raise HTTPException(403, "Access denied for this account role.")
    return user, token

@app.exception_handler(PermissionError)
async def forbidden(request, error):
    return JSONResponse(status_code=403, content={"detail": str(error)})

@app.exception_handler(ValueError)
async def invalid(request, error):
    return JSONResponse(status_code=400, content={"detail": str(error)})

@app.post("/api/auth/register", response_model=dto.UserView, status_code=201)
def register(body: dto.Registration, db: DB):
    return auth.register_passenger(db, body.name, body.email, body.password)

@app.post("/api/auth/login")
def login(body: dto.Login, db: DB):
    with attempts.guard("login", body.email):
        token = auth.sign_in(db, body.email, body.password)
        if not token:
            raise HTTPException(401, "Invalid email or password, or account suspended.")
    return {"token": token}

class ProfileChange(dto.Input):
    name: str = Field(pattern=r"\S", max_length=100)
    avatar: Literal["person", "bus", "train", "taxi", "bike"]


class MailAddress(dto.Input):
    email: str = Field(max_length=120)


class MailCode(dto.Input):
    code: str = Field(max_length=64)


class ResetPassword(MailCode, dto.Login):
    pass


class GoogleLogin(dto.Input):
    credential: str = Field(max_length=8192)


@app.get("/api/auth/options")
def options():
    return {"google": os.getenv("GOOGLE_CLIENT_ID"), "mail": accounts.mail_enabled()}


@app.post("/api/auth/google")
def google(body: GoogleLogin, db: DB):
    return {"token": accounts.google_login(db, body.credential)}


@app.get("/api/auth/profile")
def profile(db: DB, identity: Identity):
    return accounts.details(db, *identity)


@app.put("/api/auth/profile")
def change_profile(body: ProfileChange, db: DB, identity: Identity):
    user, _ = identity
    accounts.personal(user)
    user.name = body.name.strip()
    accounts.profile(db, user).avatar = body.avatar
    db.commit()
    return {"name": user.name, "avatar": body.avatar}


@app.delete("/api/auth/sessions")
def revoke_others(db: DB, identity: Identity):
    accounts.personal(identity[0])
    count = accounts.revoke(db, *identity)
    db.commit()
    return {"revoked": count}


@app.post("/api/auth/verify/request")
def request_verification(db: DB, identity: Identity, tasks: BackgroundTasks):
    accounts.personal(identity[0])
    accounts.request_code(db, identity[0].email, "verify", tasks)
    return {"ok": True}


@app.post("/api/auth/verify")
def verify_email(body: MailCode, db: DB, identity: Identity):
    with attempts.guard("verify", identity[0].email):
        accounts.consume(db, identity[0], "verify", body.code)
    return {"ok": True}


class KeyRequest(dto.Input):
    password: str = Field(max_length=128)


@app.post("/api/auth/recovery-key")
def recovery_key(body: KeyRequest, db: DB, identity: Identity):
    with attempts.guard("key", identity[0].email):
        key = accounts.issue_key(db, identity[0], body.password)
    return JSONResponse({"key": key}, headers={"Cache-Control": "no-store"})


@app.post("/api/auth/recover")
def recover(body: ResetPassword, db: DB):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    with attempts.guard("recovery", body.email):
        accounts.consume(db, user, "recovery", body.code, body.password)
    return {"ok": True}


@app.post("/api/auth/reset/request")
def request_reset(body: MailAddress, db: DB, tasks: BackgroundTasks):
    accounts.request_code(db, body.email, "reset", tasks)
    return {"ok": True}


@app.post("/api/auth/reset")
def reset_password(body: ResetPassword, db: DB):
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    with attempts.guard("reset", body.email):
        accounts.consume(db, user, "reset", body.code, body.password)
    return {"ok": True}


class ReadNotifications(dto.Input):
    ids: list[int] = Field(min_length=1, max_length=200)


@app.get("/api/notifications")
def inbox(db: DB, identity: Identity, limit: int = Query(30, ge=1, le=200),
          offset: int = Query(0, ge=0, le=2147483647)):
    user, _ = require_role(identity, "PASSENGER", "DRIVER")
    return notifications.feed(db, user, limit, offset)


@app.post("/api/notifications/read")
def read_notifications(body: ReadNotifications, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER", "DRIVER")
    return notifications.mark_read(db, user, body.ids)


class FavoriteInput(dto.Input):
    name: str = Field(min_length=1, max_length=120, pattern=r"\S")
    pos: tuple[Annotated[float, Field(ge=56.85, le=57.5)],
               Annotated[float, Field(ge=50.05, le=50.5)]] | None = None


def favorite_owner(identity):
    user, _ = require_role(identity, "PASSENGER")
    if user.email.lower().endswith("@demo.lezdezhet.test"):
        raise HTTPException(403, "Shared accounts use device storage.")
    return user.id


@app.get("/api/favorites")
def favorites(db: DB, identity: Identity):
    result = {}
    for place in db.query(FavoritePlace).filter_by(user_id=favorite_owner(identity)):
        result[place.kind] = {"name": place.name}
        if place.longitude is not None:
            result[place.kind]["pos"] = [place.longitude, place.latitude]
    return result


@app.put("/api/favorites/{kind}")
def save_favorite(kind: Literal["home", "work"], body: FavoriteInput, db: DB, identity: Identity):
    owner = favorite_owner(identity)
    db.query(User).filter_by(id=owner).update({"id": owner})
    lon, lat = body.pos or (None, None)
    db.merge(FavoritePlace(user_id=owner, kind=kind, name=body.name.strip(), longitude=lon, latitude=lat))
    db.commit()
    return {"saved": True}


@app.delete("/api/favorites/{kind}")
def delete_favorite(kind: Literal["home", "work"], db: DB, identity: Identity):
    db.query(FavoritePlace).filter_by(user_id=favorite_owner(identity), kind=kind).delete()
    db.commit()
    return {"saved": False}


class CurrentUser(dto.UserView):
    avatar: str
    session_expires_at: int


@app.get("/api/auth/me", response_model=CurrentUser)
def me(db: DB, identity: Identity):
    from app.models import AccountProfile, UserSession
    user = identity[0]
    session = db.get(UserSession, auth._digest(identity[1]))
    if session is None:
        raise HTTPException(401, "Session ended.")
    item = db.get(AccountProfile, user.id)
    return CurrentUser(**dto.UserView.model_validate(user).model_dump(), session_expires_at=session.expires_at,
                       avatar=item.avatar if item else "person")

@app.post("/api/auth/logout")
def logout(db: DB, identity: Identity):
    auth.sign_out(db, identity[1])
    return {"ok": True}

def staff_route(db, route):
    if route.transport_type == "TAXI" and db.get(taxi.TaxiRide, route.id):
        route.origin = route.destination = "—"
    return route


def route_view(db, route):
    view = dto.RouteView.model_validate(route)
    view.capacity = booking._capacity(db, route)
    return view

def booking_view(db, item, *, viewer_id):
    owner = item.user_id == viewer_id
    result = dto.BookingView.model_validate(item)
    if len(item.legs) == 1 and item.legs[0].route_segment.transport_type == "CAR":
        car = db.get(cars.CarRental, item.segment_ids[0])
        if car:
            expired = car.expires_at <= datetime.utcnow() and item.status == "confirmed"
            result.car = dto.CarView(id=car.car_id, state="expired" if expired else car.state,
                                     expires_at=car.expires_at.replace(tzinfo=timezone.utc))
    if not owner:
        result.qr_code_payload = ""
        for leg in result.legs:
            staff_route(db, leg.route_segment)
    if owner and len(item.legs) == 1 and item.legs[0].route_segment.transport_type == "TAXI":
        dispatch = db.get(taxi.TaxiDispatch, item.segment_ids[0])
        if dispatch:
            prefs = db.get(taxi.TaxiPreferences, dispatch.segment_id)
            if prefs:
                result.taxi_preferences = prefs.codes.split(",")
            result.nanny = db.get(NannyRide, dispatch.segment_id) is not None
            result.taxi_status = driver.status(dispatch, item.legs[0].route_segment)
        pickup = db.get(taxi.TaxiPickup, item.segment_ids[0])
        if dispatch:
            tracking = db.get(taxi.TaxiTracking, dispatch.segment_id)
            if tracking:
                result.dropoff_entrance = tracking.dropoff_entrance
            view = driver.passenger_view(db, dispatch, pickup, tracking)
            if dispatch.state == "completed":
                review = db.get(driver.RideReview, item.id)
                if review:
                    result.review = dto.ReviewView.model_validate(review)
            if view:
                result.driver_rating = dto.DriverRating(**driver.rating(db, dispatch.driver_id))
                result.taxi_tracking = dto.RideTracking(**view)
        if pickup:
            result.taxi_pickup = dto.PickupView(pos=(pickup.longitude, pickup.latitude), entrance=pickup.entrance)
    discount = db.get(BookingDiscount, item.id)
    if discount:
        result.discount = dto.DiscountView.model_validate(discount)
    receipt = db.get(BookingSettlement, item.id)
    return result.model_copy(update={"receipt": dto.ReceiptView.model_validate(receipt) if receipt else None,
                                     "passenger_name": item.user.name})

@app.get("/api/segments", response_model=list[dto.RouteView])
def segments(db: DB):
    return [route_view(db, item) for item in db.query(RouteSegment).filter(RouteSegment.transport_type != "CAR", ~RouteSegment.id.in_(db.query(taxi.TaxiRide.segment_id))).order_by(RouteSegment.departure_time, RouteSegment.id)]

@app.get("/api/bookings", response_model=list[dto.BookingView])
def bookings(db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER", "ADMIN")
    query = db.query(Booking).order_by(Booking.created_at.desc())
    if user.role != "ADMIN":
        query = query.filter(Booking.user_id == user.id)
    return [booking_view(db, item, viewer_id=user.id) for item in query]

@app.post("/api/bookings", response_model=dto.BookingView, status_code=201)
def checkout(body: dto.Checkout, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    item = booking.create_passenger_booking(db, user.id, **body.model_dump())
    return booking_view(db, item, viewer_id=user.id)

@app.post("/api/bookings/{booking_id}/review", response_model=dto.ReviewView, status_code=201)
def review_ride(booking_id: int, body: dto.ReviewInput, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    try:
        return driver.rate(db, user.id, booking_id, body.stars, body.comment)
    except LookupError as error:
        raise HTTPException(404, "Ride not found.") from error
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


@app.post("/api/bookings/{booking_id}/cancel")
def cancel(booking_id: int, db: DB, identity: Identity):
    user, token = require_role(identity, "PASSENGER", "ADMIN")
    cents = booking.cancel_booking(db, user.id, booking_id, admin_token=token if user.role == "ADMIN" else None)
    return {"refund_cents": cents}

@app.get("/api/operator/segments", response_model=list[dto.RouteView])
def operator_segments(db: DB, identity: Identity):
    user, _ = require_role(identity, "OPERATOR", "ADMIN")
    return [staff_route(db, route_view(db, item)) for item in booking.assigned_segments(db, user.id)]

@app.patch("/api/segments/{segment_id}")
def edit(segment_id: int, body: dto.DepartureEdit, db: DB, identity: Identity):
    operations.update_departure(db, identity[1], segment_id, **body.model_dump())
    return {"ok": True}

@app.post("/api/segments/{segment_id}/disruption")
def disrupt(segment_id: int, body: dto.Delay, db: DB, identity: Identity):
    result = disruption_engine.handle_segment_delay(db, segment_id, token=identity[1], **body.model_dump())
    if identity[0].role != "ADMIN":
        for detail in result["impacted_details"]:
            for field in ("passenger_name", "passenger_phone", "booking_reference"):
                detail.pop(field, None)
    return result

@app.post("/api/segments/{segment_id}/validate")
def validate(segment_id: int, body: dto.Validation, db: DB, identity: Identity):
    return {"valid": booking.verify_pass(db, identity[1], segment_id, body.payload)}

class DemoTopUp(BaseModel):
    model_config = ConfigDict(extra="forbid")
    amount: Literal[1000, 5000, 10000]
    request_id: UUID


@app.exception_handler(wallet.InsufficientFunds)
async def insufficient_balance(request, error):
    return JSONResponse(status_code=402, content={"detail": str(error)})


@app.get("/api/wallet")
def passenger_wallet(db: DB, identity: Identity, limit: int = Query(20, ge=1, le=100),
                     before: int | None = Query(None, gt=0)):
    user, _ = require_role(identity, "PASSENGER")
    return wallet.history(db, user.id, limit, before)


@app.post("/api/wallet/topup")
def top_up(body: DemoTopUp, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    wallet.topup(db, user.id, body.amount, str(body.request_id))
    return wallet.history(db, user.id)


class BenefitRequest(BaseModel):
    tier: Literal["student", "social"]


class BenefitDecision(BaseModel):
    revision: int
    action: Literal["approve", "reject", "revoke"]


def benefit_view(row):
    if not row:
        return {"status": "none"}
    return dict(user_id=row.user_id, tier=row.tier, status=row.state(), revision=row.revision,
                requested_at=row.requested_at.replace(tzinfo=timezone.utc),
                expires_at=row.expires_at.replace(tzinfo=timezone.utc) if row.expires_at else None)


def save_benefit(db, row, actor, action):
    db.add(AuditLog(actor_id=actor.id, action="benefit_" + action, target_type="benefit",
                    target_id=row.user_id, details=row.tier))
    try:
        db.flush()
        result = benefit_view(row)
        db.commit()
        return result
    except (IntegrityError, StaleDataError) as exc:
        db.rollback()
        raise HTTPException(409, "Refresh the benefit request.") from exc


@app.get("/api/benefit")
def my_benefit(db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return benefit_view(db.get(Benefit, user.id))


@app.post("/api/benefit")
def request_benefit(body: BenefitRequest, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    row = db.get(Benefit, user.id)
    if row and row.state() in ("pending", "approved"):
        raise HTTPException(409, "Benefit already pending or approved.")
    if not row:
        row = Benefit(user_id=user.id)
        db.add(row)
    row.tier, row.status = body.tier, "pending"
    row.requested_at, row.expires_at = datetime.utcnow(), None
    return save_benefit(db, row, user, "request")


@app.get("/api/admin/benefits")
def benefit_queue(db: DB, identity: Identity):
    require_role(identity, "ADMIN")
    rows = db.query(Benefit, User).join(User).filter(
        Benefit.status.in_(("pending", "approved")), User.role == "PASSENGER"
    ).order_by(Benefit.status.desc(), Benefit.requested_at)
    return [dict(benefit_view(row), name=user.name, email=user.email)
            for row, user in rows if row.state() != "expired"]


@app.post("/api/admin/benefits/{user_id}")
def review_benefit(user_id: int, body: BenefitDecision, db: DB, identity: Identity):
    actor, _ = require_role(identity, "ADMIN")
    row = db.get(Benefit, user_id)
    required = "approved" if body.action == "revoke" else "pending"
    if (not row or row.revision != body.revision or row.state() != required
            or actor.id == user_id or db.get(User, user_id).role != "PASSENGER"):
        raise HTTPException(409, "Refresh the benefit request.")
    row.status = {"approve":"approved", "reject":"rejected", "revoke":"revoked"}[body.action]
    row.expires_at = datetime.utcnow() + timedelta(days=365) if body.action == "approve" else None
    return save_benefit(db, row, actor, body.action)


@app.get("/api/analytics")
def staff_analytics(db: DB, identity: Identity, days: int = 7):
    from app.services import analytics
    user, _ = require_role(identity, "ADMIN", "OPERATOR")
    if days not in (7, 30, 90):
        raise HTTPException(422, "Choose 7, 30 or 90 days.")
    return analytics.report(db, user, days)


@app.get("/api/admin/accounts")
def admin_accounts(db: DB, identity: Identity):
    require_role(identity, "ADMIN")
    from sqlalchemy import func
    from app.models import AccountProfile, LastLogin, OperatorSegmentGrant

    approved = set(db.scalars(select(NannyDriver.user_id)))
    grants = {}
    for uid, segment in db.execute(
        select(OperatorSegmentGrant.user_id, RouteSegment.id)
        .join(RouteSegment, RouteSegment.id == OperatorSegmentGrant.segment_id)
        .order_by(RouteSegment.departure_time, RouteSegment.id)
    ):
        grants.setdefault(uid, []).append(segment)
    counts = dict(db.execute(select(Booking.user_id, func.count(Booking.id))
                             .group_by(Booking.user_id)).all())
    rows = db.execute(
        select(User, UserCredential.suspended, LastLogin.logged_at,
               AccountProfile.google_sub.is_not(None))
        .join(UserCredential, UserCredential.user_id == User.id)
        .outerjoin(LastLogin, LastLogin.user_id == User.id)
        .outerjoin(AccountProfile, AccountProfile.user_id == User.id)
        .order_by(User.email)
    )
    return [{
        "user": dto.UserView.model_validate(user), "suspended": suspended,
        "registered_at": user.created_at, "last_login": last_login,
        "provider": "demo" if user.email.endswith("@demo.lezdezhet.test") else
                    "google" if google else "email",
        "booking_count": counts.get(user.id, 0),
        "nanny_approved": user.id in approved, "assigned_ids": grants.get(user.id, []),
    } for user, suspended, last_login, google in rows]


class NannyApproval(BaseModel):
    approved: bool


@app.put("/api/admin/accounts/{user_id}/nanny")
def approve_driver(user_id: int, body: NannyApproval, db: DB, identity: Identity):
    actor, _ = require_role(identity, "ADMIN")
    from sqlalchemy import update
    db.execute(update(User).where(User.id == user_id).values(id=User.id))
    user = db.get(User, user_id)
    credential = db.get(UserCredential, user_id)
    if not user or user.role != "DRIVER" or not credential or credential.suspended:
        raise ValueError("Select an active driver.")
    current = db.get(NannyDriver, user_id)
    if bool(current) == body.approved:
        return {"ok": True}
    if body.approved:
        db.add(NannyDriver(user_id=user_id))
    else:
        active = select(NannyRide.segment_id).join(taxi.TaxiDispatch).where(
            taxi.TaxiDispatch.driver_id == user_id, taxi.TaxiDispatch.state.in_(driver.ACTIVE))
        if db.scalar(active):
            raise HTTPException(409, "Finish the active ride before revoking approval.")
        db.delete(current)
    db.add(AuditLog(actor_id=actor.id, action="nanny_approve" if body.approved else "nanny_revoke",
                    target_type="user", target_id=user_id))
    db.commit()
    return {"ok": True}


@app.patch("/api/admin/accounts/{user_id}")
def account_edit(user_id: int, body: dto.AccountEdit, db: DB, identity: Identity):
    auth.update_account(db, identity[1], user_id, body.role, body.suspended)
    return {"ok": True}

@app.put("/api/admin/accounts/{user_id}/segments")
def grant(user_id: int, body: dto.Grants, db: DB, identity: Identity):
    booking.set_operator_segments(db, identity[1], user_id, body.segment_ids)
    return {"ok": True}

@app.get("/api/admin/incidents")
def incident_bookings(
    db: DB, identity: Identity, q: str = Query("", max_length=40),
    state: Literal["all", "active", "affected", "missed", "cancelled"] = "all",
    before: int | None = Query(None, gt=0, le=2147483647),
):
    """Bounded staff projection. Never serialize passenger QR, identity or taxi endpoints."""
    require_role(identity, "ADMIN")
    query = select(Booking).options(
        selectinload(Booking.legs).joinedload(BookingSegment.route_segment)
    )
    reference = q.strip().upper().removeprefix("#")
    if reference:
        number = reference.split("-")[-1]
        if not number.isdecimal() or not 0 < int(number) <= 2147483647:
            return {"items": [], "more": False}
        query = query.where(Booking.id == int(number))
    if before:
        query = query.where(Booking.id < before)
    if state in ("active", "missed"):
        query = query.where(func.lower(Booking.status).in_(booking.ACTIVE))
    if state == "missed":
        query = query.where(Booking.legs.any(BookingSegment.segment_status == "missed_connection"))
    if state in ("affected", "cancelled"):
        query = query.where(func.lower(Booking.status) == ("rescheduled" if state == "affected" else state))
    rows = list(db.scalars(query.order_by(Booking.id.desc()).limit(11)))
    if rows and reference and not reference.isdecimal() and reference != rows[0].booking_reference:
        rows = []
    if not rows:
        return {"items": [], "more": False}
    receipts = {r.booking_id: r for r in db.scalars(select(BookingSettlement).where(
        BookingSettlement.booking_id.in_([row.id for row in rows])
    ))}
    segment = BookingSegment.route_segment_id
    counts = dict(db.execute(
        select(segment, func.count(Booking.id.distinct())).join(Booking, Booking.id == BookingSegment.booking_id)
        .where(segment.in_({leg.route_segment_id for row in rows for leg in row.legs}),
               func.lower(Booking.status).in_(booking.ACTIVE)).group_by(segment)
    ).all())
    items = []
    for row in rows[:10]:
        receipt = receipts.get(row.id)
        legs = []
        for leg in row.legs:
            route = leg.route_segment
            legs.append({
                "id": route.id, "mode": route.transport_type.upper(),
                "name": route.route_name if route.transport_type.upper() in ("BUS", "TRAIN") else "",
                "pickup": local_time(leg.scheduled_pickup_time),
                "status": leg.segment_status.lower(), "cancelled": route.status.lower() == "cancelled",
                "active_count": counts.get(route.id, 0),
            })
        items.append({
            "id": row.id, "reference": row.booking_reference, "status": row.status.lower(),
            "paid_cents": receipt.paid_cents if receipt else None,
            "refund_cents": receipt.refund_cents if receipt else None, "legs": legs,
        })
    return {"items": items, "more": len(rows) > 10}


@app.get("/api/admin/disruptions")
def disruptions(db: DB, identity: Identity):
    require_role(identity, "ADMIN")
    return disruption_engine.get_active_disruptions(db)

@app.get("/api/admin/audit")
def audit(db: DB, identity: Identity):
    require_role(identity, "ADMIN")
    return [{"id": log.id, "actor_id": log.actor_id, "action": log.action,
             "target_type": log.target_type, "target_id": log.target_id,
             "details": log.details, "timestamp": log.timestamp}
            for log in db.query(AuditLog).order_by(AuditLog.timestamp.desc(), AuditLog.id.desc()).limit(200)]


@app.get("/api/city/routes")
def city_routes(db: DB):
    from app.services.city import network
    return network(db)


@app.get("/api/city/plan")
def city_plan(db: DB, origin: str, destination: str, max_transfers: int = Query(2, ge=0, le=2)):
    from app.services.city import network, plan
    routes = network(db)
    names = {name for route in routes for name in route["stops"]}
    if origin == destination or not {origin, destination} <= names:
        raise HTTPException(422, "Choose two different city stops.")
    return {"journey": plan(routes, origin, destination, max_transfers), "estimated": True}


class CityJourney(BaseModel):
    fare_tier: FareTier = "standard"
    start: str | None = None
    end: str | None = None
    origin: tuple[float, float] | None = None
    destination: tuple[float, float] | None = None
    priority: Literal["fastest", "cheapest", "comfortable"] = "fastest"
    max_transfers: int = Field(default=2, ge=0, le=2)


@app.post("/api/city/journey")
def city_journey(query: CityJourney, db: DB):
    from app.services.city import network
    from app.services.mobility import nearby, ranked_plan
    routes = network(db)
    names = {s for route in routes for s in route["stops"]}

    def options(name, point):
        if point is None and name in names:
            return [dict(name=name)]
        if name is None and point and 57.05 <= point[0] <= 57.42 and 50.18 <= point[1] <= 50.40:
            return nearby(point, routes)
        raise HTTPException(422, "Choose a stop or coordinates in Aktobe.")

    starts = options(query.start, query.origin)
    ends = options(query.end, query.destination)
    if query.start == query.end and query.origin == query.destination:
        raise HTTPException(422, "Choose different locations.")
    base = {r["number"]: r["estimate_kzt"] for r in routes}
    routes = [dict(r, estimate_kzt=bus_price(r["estimate_kzt"], query.fare_tier)) for r in routes]
    trip = ranked_plan(routes, {s["name"] for s in starts}, {s["name"] for s in ends},
                       query.max_transfers, query.priority, query.origin, query.destination)
    if trip:
        trip["base_total"] = sum(base[leg["number"]] for leg in trip["legs"])
    return dict(journey=trip, starts=starts, ends=ends, estimated=True)


@app.post("/api/city/timetable")
def city_timetable(body: timetable.Request, db: DB):
    from app.services.city import network
    return dict(options=timetable.preview(network(db), body, datetime.utcnow()),
                rules=timetable.rules(), timezone="Asia/Aqtobe", estimated=True)


@app.post("/api/city/bookings", response_model=dto.BookingView, status_code=201)
def city_checkout(body: timetable.Purchase, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return booking_view(db, timetable.purchase(db, user.id, body), viewer_id=user.id)


@app.get("/api/city/arrivals")
def city_arrivals(number: str, db: DB):
    from app.services.city import network
    number = timetable.route_number(number)
    route = next((r for r in network(db) if r["number"] == number), None)
    if not route or number not in timetable.SERVICE:
        raise HTTPException(404, "Unknown bus.")
    return timetable.arrivals(route, datetime.utcnow())

@app.get("/api/city/map")
def city_map():
    from app.services.city import PATHS, PLATFORMS
    from app.services.walking_transfers import DEFAULT_AKTOBE_COORDS
    return {"points": PLATFORMS, "roads": PATHS["roads"], "demo": DEFAULT_AKTOBE_COORDS}


class AddressQuery(BaseModel):
    q: str = Field(min_length=1, max_length=120)


@app.post("/api/city/addresses")
def city_addresses(body: AddressQuery):
    from app.services.mobility import addresses
    return addresses(body.q)


@app.get("/api/cars")
def fleet(db: DB, identity: Identity):
    require_role(identity, "PASSENGER")
    return cars.fleet(db)


@app.post("/api/cars", response_model=dto.BookingView, status_code=201)
def rent_car(body: cars.Purchase, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return booking_view(db, cars.purchase(db, user.id, body), viewer_id=user.id)


@app.post("/api/cars/{booking_id}/{action}", response_model=dto.BookingView)
def car_action(booking_id: int, action: Literal["unlock","lock","finish"], body: cars.Key, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return booking_view(db, cars.control(db, user.id, booking_id, action, body.key), viewer_id=user.id)


@app.get("/api/bookings/{booking_id}/chat")
def read_chat(booking_id: int, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER", "DRIVER")
    return chat.history(db, user, booking_id)


@app.post("/api/bookings/{booking_id}/chat")
def send_chat(booking_id: int, body: chat.Send, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER", "DRIVER")
    return chat.send(db, user, booking_id, body)


@app.post("/api/bookings/{booking_id}/chat/read")
def chat_seen(booking_id: int, body: chat.Read, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER", "DRIVER")
    return chat.mark_read(db, user, booking_id, body.through)


@app.put("/api/driver/vehicle")
def set_vehicle(body: safety.Vehicle, db: DB, identity: Identity):
    user, _ = require_role(identity, "DRIVER")
    return safety.save_vehicle(db, user.id, body)


@app.post("/api/bookings/{booking_id}/pin")
def ride_pin(booking_id: int, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return JSONResponse(safety.reveal_pin(db, user.id, booking_id), headers={"Cache-Control": "no-store"})


@app.post("/api/bookings/{booking_id}/report")
def ride_report(booking_id: int, body: safety.Report, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return safety.report(db, user.id, booking_id, body.reason)


@app.post("/api/bookings/{booking_id}/share")
def share_ride(booking_id: int, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return safety.issue(db, user.id, booking_id)


@app.delete("/api/bookings/{booking_id}/share")
def unshare_ride(booking_id: int, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return safety.revoke(db, user.id, booking_id)


@app.post("/api/ride-status")
def ride_status(body: safety.Capability, db: DB):
    return safety.lookup(db, body.token)


@app.get("/api/taxi/availability")
def taxi_availability(db: DB, identity: Identity, nanny: bool = False):
    user, _ = require_role(identity, "PASSENGER")
    return {"eligible": driver.eligible(db, user, nanny)}


@app.post("/api/taxi/quote")
def taxi_quote(body: taxi.Route):
    return taxi.quote(body)


@app.post("/api/taxi/bookings", response_model=dto.BookingView, status_code=201)
def taxi_checkout(body: taxi.Purchase, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return booking_view(db, taxi.purchase(db, user.id, body), viewer_id=user.id)


@app.get("/api/rail")
def rail_board(db: DB):
    return rail.board(db)


@app.post("/api/rail/bookings", response_model=dto.BookingView, status_code=201)
def rail_checkout(body: rail.Purchase, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return booking_view(db, rail.purchase(db, user.id, body), viewer_id=user.id)


@app.post("/api/connections")
def connection_options(body: connections.Query, db: DB):
    return [item[1] for item in connections.plans(db, body)]


@app.post("/api/connections/bookings", response_model=dto.BookingView, status_code=201)
def connection_checkout(body: connections.Purchase, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    return booking_view(db, connections.purchase(db, user.id, body), viewer_id=user.id)


class ShiftChange(dto.Input):
    paused: bool = Field(strict=True)


@app.put("/api/driver/shift")
def driver_shift(body: ShiftChange, db: DB, identity: Identity):
    user, _ = require_role(identity, "DRIVER")
    return driver.set_pause(db, user.id, body.paused)


@app.get("/api/driver")
def driver_board(db: DB, identity: Identity):
    user, _ = require_role(identity, "DRIVER")
    return driver.board(db, user.id)


@app.post("/api/driver/{booking_id}/location")
def driver_location(booking_id: int, body: driver.Fix, db: DB, identity: Identity):
    user, _ = require_role(identity, "DRIVER")
    return driver.locate(db, user.id, booking_id, body)


@app.post("/api/driver/{booking_id}/{state}")
def driver_action(booking_id: int, state: str, db: DB, identity: Identity, body: driver.Confirmation | None = None):
    user, _ = require_role(identity, "DRIVER")
    return driver.advance(db, user.id, booking_id, state, body.pin if body else None)


@app.get("/api/support")
def list_tickets(db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER", "ADMIN")
    return support.tickets(db, user)


@app.post("/api/support", status_code=201)
def open_ticket(body: support.Request, db: DB, identity: Identity):
    user, _ = require_role(identity, "PASSENGER")
    ticket = support.create(db, user.id, **body.model_dump())
    db.commit()
    return support.view(db, ticket)


@app.post("/api/support/{ticket_id}")
def reply_ticket(ticket_id: int, body: support.Decision, db: DB, identity: Identity):
    user, token = require_role(identity, "PASSENGER", "ADMIN")
    return support.respond(db, user, token, ticket_id, body)
