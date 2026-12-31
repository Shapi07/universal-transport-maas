"""Private passenger conversations and atomic simulated refund decisions."""
from datetime import datetime
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update

from app.models import Booking, BookingSettlement, SupportMessage, SupportTicket, User
from app.services import booking
from app.services.audit import record

ACTIVE = ("open", "review")


class Request(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    category: Literal["support", "complaint", "refund"]
    booking_id: int | None = Field(default=None, gt=0)
    text: str = Field(min_length=1, max_length=1200)


class Decision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    action: Literal["reply", "resolve", "reject", "refund"] = "reply"
    text: str = Field(default="", max_length=1200)


def view(db, ticket):
    item = db.get(Booking, ticket.booking_id) if ticket.booking_id else None
    receipt = db.get(BookingSettlement, item.id) if item else None
    return dict(id=ticket.id, category=ticket.category, status=ticket.status,
                booking_id=ticket.booking_id, reference=item.booking_reference if item else None,
                paid_cents=receipt.paid_cents if receipt else None, refund_cents=ticket.refund_cents,
                updated=ticket.updated.isoformat() + "Z",
                messages=[dict(admin=m.admin, text=m.text, sent=m.sent.isoformat() + "Z")
                          for m in ticket.messages])


def tickets(db, user):
    query = select(SupportTicket)
    if user.role != "ADMIN":
        query = query.where(SupportTicket.user_id == user.id)
    return [view(db, row) for row in db.scalars(query.order_by(SupportTicket.updated.desc()))]


def create(db, uid, category, booking_id, text=""):
    if category == "refund" and not booking_id:
        raise HTTPException(422, "Select a booking.")
    if booking_id:
        item = db.get(Booking, booking_id)
        if not item or item.user_id != uid:
            raise HTTPException(404, "Booking unavailable.")
    if category == "refund":
        db.execute(update(User).where(User.id == uid).values(id=User.id))
        receipt = db.get(BookingSettlement, booking_id)
        if (item.status not in booking.ACTIVE or not receipt or not receipt.paid_cents
                or receipt.refund_cents is not None or db.scalar(select(SupportTicket.id).where(
                    SupportTicket.booking_id == booking_id, SupportTicket.category == "refund",
                    SupportTicket.status.in_(ACTIVE)))):
            raise HTTPException(409, "Refund unavailable or already requested.")
    ticket = SupportTicket(user_id=uid, category=category, booking_id=booking_id)
    if text:
        ticket.messages.append(SupportMessage(admin=False, text=text))
    db.add(ticket)
    db.flush()
    record(db, uid, "support_open", "ticket", ticket.id)
    return ticket


def respond(db, user, token, ticket_id, body):
    admin = user.role == "ADMIN"
    if not admin and body.action != "reply":
        raise HTTPException(403, "Admin only.")
    if not body.text and body.action != "refund":
        raise HTTPException(422, "Enter a message.")
    query = update(SupportTicket).where(SupportTicket.id == ticket_id)
    if not admin:
        query = query.where(SupportTicket.user_id == user.id)
    if not db.execute(query.values(updated=SupportTicket.updated)).rowcount:
        raise HTTPException(404, "Ticket unavailable.")
    ticket = db.get(SupportTicket, ticket_id)
    if ticket.status not in ACTIVE:
        raise HTTPException(409, "Ticket closed.")
    if body.action == "refund":
        if ticket.category != "refund" or ticket.user_id == user.id:
            raise HTTPException(409, "Refund unavailable.")
        try:
            ticket.refund_cents = booking.cancel_booking(
                db, ticket.user_id, ticket.booking_id, admin_token=token, support_refund=True)
        except ValueError as exc:
            raise HTTPException(409, "Refund unavailable.") from exc
        ticket.status = "refunded"
    elif body.action == "reply":
        ticket.status = "review" if admin else "open"
    else:
        if body.action == "resolve" and ticket.category == "refund":
            raise HTTPException(409, "Choose a refund decision.")
        ticket.status = "resolved" if body.action == "resolve" else "rejected"
    if body.text:
        ticket.messages.append(SupportMessage(admin=admin, text=body.text))
    ticket.updated = datetime.utcnow()
    record(db, user.id, "support_" + body.action, "ticket", ticket.id)
    db.commit()
    return view(db, ticket)
