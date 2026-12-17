"""Demo KZT ledger. Positive entries credit the passenger, negative ones debit."""
from datetime import timezone
from sqlalchemy import func, select, update

from app.models import Booking, User, WalletEntry

INITIAL_CENTS = 5_000_000
TOPUPS = (1000, 5000, 10000)


class InsufficientFunds(ValueError):
    pass


def lock(db, user_id):
    # Serialize balance checks and inserts on SQLite and PostgreSQL.
    if db.get_bind().dialect.name == "postgresql":
        db.execute(select(User.id).filter_by(id=user_id).with_for_update(key_share=True))
        return
    db.execute(update(User).where(User.id == user_id).values(id=User.id)
               .execution_options(synchronize_session=False))


def balance(db, user_id):
    change = db.scalar(select(func.sum(WalletEntry.amount_cents)).filter_by(user_id=user_id))
    return INITIAL_CENTS + (change or 0)


def charge(db, booking, cents):
    lock(db, booking.user_id)
    if cents > balance(db, booking.user_id):
        raise InsufficientFunds("Insufficient demo balance.")
    db.add(WalletEntry(user_id=booking.user_id, kind="payment",
                       amount_cents=-cents, booking_id=booking.id))


def refund(db, booking, cents):
    # Earlier simulated card purchases never debited a wallet.
    payment = db.scalar(select(WalletEntry.id).filter_by(booking_id=booking.id, kind="payment"))
    if payment:
        lock(db, booking.user_id)
        db.add(WalletEntry(user_id=booking.user_id, kind="refund",
                           amount_cents=cents, booking_id=booking.id))


def topup(db, user_id, amount, request_id):
    if amount not in TOPUPS:
        raise ValueError("Unknown top-up amount.")
    lock(db, user_id)
    previous = db.scalar(select(WalletEntry).filter_by(user_id=user_id, request_id=request_id))
    if previous:
        if previous.amount_cents != amount * 100:
            raise ValueError("Top-up reference already used.")
    else:
        db.add(WalletEntry(user_id=user_id, kind="topup", amount_cents=amount * 100,
                           request_id=request_id))
    db.commit()


def history(db, user_id, limit=20, before=None):
    query = (select(WalletEntry, Booking).outerjoin(Booking)
             .where(WalletEntry.user_id == user_id).order_by(WalletEntry.id.desc()))
    if before is not None:
        query = query.where(WalletEntry.id < before)
    rows = db.execute(query.limit(limit + 1)).all()
    items = [dict(id=e.id, kind=e.kind, amount_cents=e.amount_cents,
                  timestamp=e.created_at.replace(tzinfo=timezone.utc),
                  reference=b.booking_reference if b else None)
             for e, b in rows[:limit]]
    return dict(balance_cents=balance(db, user_id), initial_cents=INITIAL_CENTS,
                items=items, next=items[-1]["id"] if len(rows) > limit else None)
