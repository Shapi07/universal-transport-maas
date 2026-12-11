"""Streamlit HTTP client. The UI never opens a database session."""
from datetime import datetime, timezone
import os
from types import SimpleNamespace
import requests

_send = requests.request

class APIUnavailable(RuntimeError):
    pass

def object_view(value):
    if isinstance(value, list):
        return [object_view(item) for item in value]
    if isinstance(value, dict):
        fields = {}
        for key, item in value.items():
            if isinstance(item, str) and key in {"departure_time", "arrival_time", "scheduled_pickup_time", "created_at", "timestamp"}:
                item = datetime.fromisoformat(item.replace("Z", "+00:00"))
                if item.tzinfo:
                    item = item.astimezone(timezone.utc).replace(tzinfo=None)
            fields[key] = object_view(item)
        return SimpleNamespace(**fields)
    return value

class APIClient:
    def __init__(self, token=None):
        self.token = token
        self.base_url = os.getenv("LEZDEZHET_API_URL", "http://127.0.0.1:8000").rstrip("/")

    def request(self, method, path, **kwargs):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            response = _send(method, self.base_url + path, headers=headers, timeout=(2, 15), **kwargs)
        except requests.RequestException as error:
            raise APIUnavailable("Backend unavailable. Start FastAPI and check LEZDEZHET_API_URL.") from error
        if response.status_code == 401:
            raise PermissionError("Your session ended. Sign in again to continue.")
        if response.status_code >= 400:
            detail = response.json().get("detail", "Request failed.")
            if response.status_code == 403:
                raise PermissionError(str(detail))
            raise ValueError(str(detail))
        return response.json()

    def objects(self, path):
        return object_view(self.request("GET", path))

    def segments(self):
        return self.objects("/api/segments")

    def bookings(self):
        return self.objects("/api/bookings")

ACTIVE = {"confirmed", "rescheduled"}

def register_passenger(db, name, email, password):
    return db.request("POST", "/api/auth/register", json=dict(name=name, email=email, password=password))

def sign_in(db, email, password):
    try:
        return db.request("POST", "/api/auth/login", json=dict(email=email, password=password))["token"]
    except PermissionError:
        return None

def session_user(db, token):
    db.token = token
    if not token:
        return None
    try:
        return db.objects("/api/auth/me")
    except PermissionError:
        return None

def sign_out(db, token):
    db.request("POST", "/api/auth/logout")

def get_all_locations(db):
    return db.request("GET", "/api/stops")

def create_passenger_booking(db, user_id, **payload):
    return object_view(db.request("POST", "/api/bookings", json=payload))

def cancel_booking(db, user_id, booking_id, **unused):
    return db.request("POST", f"/api/bookings/{booking_id}/cancel")["refund_cents"]

def assigned_segments(db, user_id):
    return db.objects("/api/operator/segments")

def _capacity(db, route):
    return route.capacity

def update_departure(db, token, segment_id, **payload):
    db.request("PATCH", f"/api/segments/{segment_id}", json=payload)

def handle_segment_delay(db, segment_id, delay_minutes, reason="Technical disruption reported", *, token=None, cancelled=False):
    return db.request("POST", f"/api/segments/{segment_id}/disruption",
                      json=dict(delay_minutes=delay_minutes, reason=reason, cancelled=cancelled))

def verify_pass(db, token, segment_id, payload):
    return db.request("POST", f"/api/segments/{segment_id}/validate", json={"payload": payload})["valid"]

def update_account(db, token, user_id, role, suspended):
    db.request("PATCH", f"/api/admin/accounts/{user_id}", json=dict(role=role.value, suspended=suspended))

def set_operator_segments(db, token, user_id, segment_ids):
    db.request("PUT", f"/api/admin/accounts/{user_id}/segments", json={"segment_ids": segment_ids})

def get_active_disruptions(db):
    return db.request("GET", "/api/admin/disruptions")
