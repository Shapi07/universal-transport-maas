"""Public read-only timetable API sharing the Streamlit routing service."""
from contextlib import asynccontextmanager
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from app.database import get_db, init_db
from app.services.routing_engine import get_all_locations, find_multimodal_routes
from app.timeutils import AKTOBE_TZ, utc_from_local


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="LezdeZheT Search API", version="0.2.0", lifespan=lifespan)


class SearchQuery(BaseModel):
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


class Journey(BaseModel):
    segment_ids: list[int]
    origin: str
    destination: str
    departure_time: datetime
    arrival_time: datetime
    total_duration_minutes: int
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
        for item in [journey, *journey["segments"]]:
            for key in ("departure_time", "arrival_time"):
                item[key] = item[key].replace(tzinfo=timezone.utc)
    return {"journeys": journeys}
