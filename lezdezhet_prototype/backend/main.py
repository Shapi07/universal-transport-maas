"""FastAPI REST API endpoints for LezdeZheT MaaS platform."""

from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import List, Optional
import uuid

from fastapi import FastAPI, Depends, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .database import engine, get_db, init_db
from .models import User, Booking, Route_Segment, Disruption_Log
from .schemas import (
    UserResponse,
    BookingResponse,
    BookingCreate,
    RouteSegmentResponse,
    DisruptionLogResponse,
    DelayRequest,
    DelayResponse,
    CarShareUnlockRequest,
    CarShareUnlockResponse,
)
from .services.disruption import (
    apply_segment_delay,
    simulate_train_delay_for_active_booking,
)
from .services.seed import (
    reset_and_seed_database,
    generate_qr_hash,
    AVAILABLE_CATALOG_ITINERARIES,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initializes tables and seeds initial data on app startup."""
    init_db(seed_if_empty=True)
    yield


app = FastAPI(
    title="LezdeZheT - Universal Public Transport MaaS API",
    description=(
        "Production-ready backend API for LezdeZheT Mobility-as-a-Service (MaaS) platform. "
        "Unifies Trains, Buses, Taxis, and Car Sharing with a single master QR pass "
        "and Dynamic Disruption Recovery."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for local Streamlit and web frontends
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==============================================================================
# Health & Database Management
# ==============================================================================
@app.get("/health", tags=["Health"])
@app.get("/api/health", tags=["Health"])
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "app": "LezdeZheT MaaS", "timestamp": datetime.utcnow().isoformat()}


@app.post("/api/seed", tags=["Database"])
def reset_seed(db: Session = Depends(get_db)):
    """Resets and re-seeds database with initial mock users and bookings."""
    reset_and_seed_database(db)
    return {"status": "success", "message": "Database reset and seeded successfully"}


# ==============================================================================
# Users
# ==============================================================================
@app.get("/api/users", response_model=List[UserResponse], tags=["Users"])
def get_users(role: Optional[str] = None, db: Session = Depends(get_db)):
    """List all registered users, optionally filtered by role."""
    query = db.query(User)
    if role:
        query = query.filter(User.role.ilike(role))
    return query.all()


@app.get("/api/users/{user_id}", response_model=UserResponse, tags=["Users"])
def get_user(user_id: int, db: Session = Depends(get_db)):
    """Get user by ID."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


# ==============================================================================
# Bookings (Single Journey Pass)
# ==============================================================================
@app.get("/api/bookings", response_model=List[BookingResponse], tags=["Bookings"])
def get_bookings(
    user_id: Optional[int] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
):
    """List bookings with optional user and status filters."""
    query = db.query(Booking)
    if user_id:
        query = query.filter(Booking.user_id == user_id)
    if status_filter:
        query = query.filter(Booking.status == status_filter)
    return query.order_by(Booking.id.desc()).all()


@app.get("/api/bookings/{booking_id}", response_model=BookingResponse, tags=["Bookings"])
def get_booking(booking_id: int, db: Session = Depends(get_db)):
    """Get single booking pass details including all route segments."""
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return booking


@app.post("/api/bookings", response_model=BookingResponse, status_code=status.HTTP_201_CREATED, tags=["Bookings"])
def create_booking(booking_in: BookingCreate, db: Session = Depends(get_db)):
    """Creates a new Single Journey Pass with combined multimodal segments."""
    user = db.query(User).filter(User.id == booking_in.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {booking_in.user_id} not found")

    if not booking_in.segments:
        raise HTTPException(status_code=400, detail="At least one route segment is required")

    total_price = sum(s.price for s in booking_in.segments)
    ref = f"LZD-{uuid.uuid4().hex[:6].upper()}"
    qr_hash = generate_qr_hash(ref, user.email)

    new_booking = Booking(
        user_id=user.id,
        status="Active",
        total_price=total_price,
        qr_hash=qr_hash,
        booking_reference=ref,
        created_at=datetime.utcnow(),
    )
    db.add(new_booking)
    db.flush()

    for seg_data in booking_in.segments:
        segment = Route_Segment(
            booking_id=new_booking.id,
            transport_type=seg_data.transport_type,
            departure_time=seg_data.departure_time,
            arrival_time=seg_data.arrival_time,
            price=seg_data.price,
            status="Scheduled",
            origin=seg_data.origin,
            destination=seg_data.destination,
            vehicle_info=seg_data.vehicle_info,
        )
        db.add(segment)

    db.commit()
    db.refresh(new_booking)
    return new_booking


# ==============================================================================
# Route Segments
# ==============================================================================
@app.get("/api/segments", response_model=List[RouteSegmentResponse], tags=["Route Segments"])
def get_segments(
    transport_type: Optional[str] = None,
    segment_status: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
):
    """List route segments across trips."""
    query = db.query(Route_Segment)
    if transport_type:
        query = query.filter(Route_Segment.transport_type.ilike(transport_type))
    if segment_status:
        query = query.filter(Route_Segment.status == segment_status)
    return query.order_by(Route_Segment.departure_time.asc()).all()


# ==============================================================================
# Disruption Recovery Engine
# ==============================================================================
@app.post("/api/segments/{segment_id}/delay", response_model=DelayResponse, tags=["Disruption Recovery"])
def log_segment_delay(
    segment_id: int,
    payload: DelayRequest,
    db: Session = Depends(get_db),
):
    """Logs a delay for a segment and runs the dynamic disruption recovery algorithm

    to reschedule downstream connections at zero extra cost.
    """
    if payload.segment_id != segment_id:
        raise HTTPException(status_code=400, detail="Segment ID mismatch between path and body")

    try:
        result = apply_segment_delay(
            db=db,
            segment_id=segment_id,
            delay_minutes=payload.delay_minutes,
            reason=payload.reason,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return DelayResponse(
        success=result["success"],
        message=result["message"],
        delay_minutes=result["delay_minutes"],
        primary_segment=result["primary_segment"],
        rescheduled_segments=result["rescheduled_segments"],
        booking_id=result["booking_id"],
        booking_total_price=result["booking_total_price"],
        price_preserved=result["price_preserved"],
        disruption_log_id=result["disruption_log_id"],
    )


@app.post("/api/disruptions/simulate-train-delay", tags=["Disruption Recovery"])
def trigger_train_delay_simulation(
    delay_minutes: int = Query(30, gt=0),
    reason: str = Query("Signal Failure & Rail Line Congestion"),
    db: Session = Depends(get_db),
):
    """1-Click Disruption Simulator Endpoint for Demonstrations.

    Finds active train booking and automatically reschedules connecting taxi/car-share.
    """
    try:
        result = simulate_train_delay_for_active_booking(
            db=db,
            delay_minutes=delay_minutes,
            reason=reason,
        )
        # Format response
        return {
            "success": True,
            "message": result["message"],
            "delay_minutes": result["delay_minutes"],
            "reason": result["reason"],
            "disruption_log_id": result["disruption_log_id"],
            "booking_id": result["booking_id"],
            "booking_total_price": result["booking_total_price"],
            "price_preserved": result["price_preserved"],
            "before_snapshot": result.get("before_snapshot", []),
            "after_snapshot": result.get("after_snapshot", []),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/disruptions/logs", response_model=List[DisruptionLogResponse], tags=["Disruption Recovery"])
def get_disruption_logs(db: Session = Depends(get_db)):
    """Retrieve audit history of all logged transit disruptions."""
    return db.query(Disruption_Log).order_by(Disruption_Log.id.desc()).all()


# ==============================================================================
# Car Sharing Integration
# ==============================================================================
@app.post("/api/carshare/unlock", response_model=CarShareUnlockResponse, tags=["Car Sharing"])
def unlock_carshare_vehicle(
    payload: CarShareUnlockRequest,
    db: Session = Depends(get_db),
):
    """Validates the Single Journey Pass master QR hash to unlock the car sharing vehicle."""
    segment = db.query(Route_Segment).filter(Route_Segment.id == payload.segment_id).first()
    if not segment:
        raise HTTPException(status_code=404, detail="CarShare segment not found")

    if segment.transport_type != "CarShare":
        raise HTTPException(status_code=400, detail="Target segment is not a CarShare vehicle")

    booking = segment.booking
    if not booking:
        raise HTTPException(status_code=400, detail="Segment is not attached to a valid booking")

    if booking.qr_hash != payload.qr_hash:
        raise HTTPException(
            status_code=403,
            detail="QR hash verification failed: unauthorized or invalid digital key",
        )

    return CarShareUnlockResponse(
        success=True,
        message="Digital key authenticated! Vehicle doors unlocked and immobilizer disengaged.",
        vehicle_info=segment.vehicle_info,
        booking_reference=booking.booking_reference,
    )


# ==============================================================================
# Search Catalog
# ==============================================================================
@app.get("/api/search", tags=["Search"])
def search_itineraries(
    origin: Optional[str] = None,
    destination: Optional[str] = None,
):
    """Returns available multimodal travel itineraries matching origin/destination."""
    results = AVAILABLE_CATALOG_ITINERARIES
    if origin:
        results = [r for r in results if origin.lower() in r["origin"].lower()]
    if destination:
        results = [r for r in results if destination.lower() in r["destination"].lower()]
    return results
