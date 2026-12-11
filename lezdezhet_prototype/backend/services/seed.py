"""Database seeding and mock data populator for LezdeZheT MaaS."""

import hashlib
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from ..models import User, Booking, Route_Segment, Disruption_Log


def generate_qr_hash(booking_ref: str, user_email: str) -> str:
    """Generates a secure, deterministic hex QR hash for single journey passes."""
    salt = "LEZDEZHET-MAAS-2026"
    raw = f"{booking_ref}:{user_email}:{salt}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def seed_database_if_empty(db: Session) -> bool:
    """Seeds initial users, bookings, and route segments if the database is empty."""
    user_count = db.query(User).count()
    if user_count > 0:
        return False  # Already seeded

    return reset_and_seed_database(db)


def reset_and_seed_database(db: Session) -> bool:
    """Clears existing data and populates fresh mock data for demo."""
    # Delete in cascade order
    db.query(Disruption_Log).delete()
    db.query(Route_Segment).delete()
    db.query(Booking).delete()
    db.query(User).delete()
    db.commit()

    # 1. Create Users
    alice = User(
        name="Alice Nurmaganbet",
        email="alice@lezdezhet.kz",
        role="Passenger",
    )
    bob = User(
        name="Bob Kenesov",
        email="bob@lezdezhet.kz",
        role="Passenger",
    )
    operator = User(
        name="Timur Sadykov (Transit Dispatcher)",
        email="dispatcher@railway.kz",
        role="Operator",
    )
    admin = User(
        name="Elena Kim (MaaS System Architect)",
        email="admin@lezdezhet.kz",
        role="Admin",
    )
    db.add_all([alice, bob, operator, admin])
    db.flush()

    # Reference base time (e.g., today at 08:30)
    now = datetime.now()
    base_time = datetime(now.year, now.month, now.day, 8, 30, 0)

    # 2. Seed Alice's Active Multimodal Booking (Train + Taxi)
    # Target for 1-Click Train Disruption Simulation!
    alice_qr = generate_qr_hash("LZD-ALICE-TRN-TXI", alice.email)
    booking_alice = Booking(
        user_id=alice.id,
        status="Active",
        total_price=33.0,
        qr_hash=alice_qr,
        booking_reference="LZD-74921",
        created_at=base_time - timedelta(days=1),
    )
    db.add(booking_alice)
    db.flush()

    seg1_train = Route_Segment(
        booking_id=booking_alice.id,
        transport_type="Train",
        origin="Astana Nurly Zhol",
        destination="Karaganda Station",
        departure_time=base_time,  # 08:30
        arrival_time=base_time + timedelta(hours=3),  # 11:30
        price=25.0,
        status="Scheduled",
        vehicle_info="Talgo Express #702 (Car 4, Seat 18)",
    )

    seg2_taxi = Route_Segment(
        booking_id=booking_alice.id,
        transport_type="Taxi",
        origin="Karaganda Station",
        destination="City Center Hotel",
        departure_time=base_time + timedelta(hours=3, minutes=15),  # 11:45 (15 min transfer buffer)
        arrival_time=base_time + timedelta(hours=3, minutes=45),  # 12:15
        price=8.0,
        status="Scheduled",
        vehicle_info="EcoTaxi MaaS Partner (Toyota Camry #042KZ)",
    )
    db.add_all([seg1_train, seg2_taxi])

    # 3. Seed Bob's Active Multimodal Booking (Bus + CarShare)
    # Demonstrates Car Sharing & Digital QR Key Unlock
    bob_qr = generate_qr_hash("LZD-BOB-BUS-CSH", bob.email)
    booking_bob = Booking(
        user_id=bob.id,
        status="Active",
        total_price=15.0,
        qr_hash=bob_qr,
        booking_reference="LZD-88304",
        created_at=base_time - timedelta(hours=5),
    )
    db.add(booking_bob)
    db.flush()

    seg3_bus = Route_Segment(
        booking_id=booking_bob.id,
        transport_type="Bus",
        origin="Almaty 2 Station",
        destination="Medeu Gondola Base",
        departure_time=base_time + timedelta(minutes=30),  # 09:00
        arrival_time=base_time + timedelta(minutes=75),  # 09:45
        price=2.5,
        status="Scheduled",
        vehicle_info="EcoBus Express #12 (Platform 3)",
    )

    seg4_carshare = Route_Segment(
        booking_id=booking_bob.id,
        transport_type="CarShare",
        origin="Medeu Parking Lot A",
        destination="Shymbulak Mountain Base",
        departure_time=base_time + timedelta(minutes=90),  # 10:00 (15 min buffer)
        arrival_time=base_time + timedelta(minutes=120),  # 10:30
        price=12.5,
        status="Scheduled",
        vehicle_info="Anytime Drive VW Polo #774-ABC-02 (Keyless QR Pass)",
    )
    db.add_all([seg3_bus, seg4_carshare])

    # 4. Seed a completed historical trip for Alice
    hist_qr = generate_qr_hash("LZD-ALICE-PAST-TRIP", alice.email)
    booking_past = Booking(
        user_id=alice.id,
        status="Completed",
        total_price=18.0,
        qr_hash=hist_qr,
        booking_reference="LZD-55109",
        created_at=base_time - timedelta(days=3),
    )
    db.add(booking_past)
    db.flush()

    seg_past_bus = Route_Segment(
        booking_id=booking_past.id,
        transport_type="Bus",
        origin="Astana Central",
        destination="Kabanbay Ave",
        departure_time=base_time - timedelta(days=3, hours=4),
        arrival_time=base_time - timedelta(days=3, hours=3, minutes=30),
        price=3.0,
        status="Scheduled",
        vehicle_info="City Shuttle #10",
    )
    seg_past_taxi = Route_Segment(
        booking_id=booking_past.id,
        transport_type="Taxi",
        origin="Kabanbay Ave",
        destination="Airport Terminal",
        departure_time=base_time - timedelta(days=3, hours=3, minutes=15),
        arrival_time=base_time - timedelta(days=3, hours=2, minutes=45),
        price=15.0,
        status="Scheduled",
        vehicle_info="Airport Taxi Cab #19",
    )
    db.add_all([seg_past_bus, seg_past_taxi])

    db.commit()
    return True


# Pre-configured catalog of multimodal routes for passenger search
AVAILABLE_CATALOG_ITINERARIES = [
    {
        "id": "CAT-01",
        "origin": "Astana Nurly Zhol",
        "destination": "Burabay Lake Resort",
        "title": "Capital to Burabay Nature Escape",
        "total_duration": "2h 45m",
        "co2_savings_kg": 14.2,
        "segments": [
            {
                "transport_type": "Train",
                "origin": "Astana Nurly Zhol",
                "destination": "Burabay Station",
                "duration_minutes": 135,
                "price": 20.0,
                "vehicle_info": "Talgo Electrotourist #705",
            },
            {
                "transport_type": "Taxi",
                "origin": "Burabay Station",
                "destination": "Burabay Lake Resort",
                "duration_minutes": 30,
                "price": 8.0,
                "vehicle_info": "National Park EcoCab #11",
            },
        ],
    },
    {
        "id": "CAT-02",
        "origin": "Almaty 2 Station",
        "destination": "Shymbulak Mountain Base",
        "title": "Urban Transit to Mountain Ski Haven",
        "total_duration": "1h 30m",
        "co2_savings_kg": 9.5,
        "segments": [
            {
                "transport_type": "Bus",
                "origin": "Almaty 2 Station",
                "destination": "Medeu Gondola Base",
                "duration_minutes": 45,
                "price": 2.5,
                "vehicle_info": "EcoBus Rapid Line #12",
            },
            {
                "transport_type": "CarShare",
                "origin": "Medeu Gondola Base",
                "destination": "Shymbulak Mountain Base",
                "duration_minutes": 30,
                "price": 12.5,
                "vehicle_info": "Anytime Drive All-Wheel AWD VW Polo",
            },
        ],
    },
    {
        "id": "CAT-03",
        "origin": "Astana Left Bank",
        "destination": "Nursultan Nazarbayev Airport",
        "title": "Business Express Commute",
        "total_duration": "55m",
        "co2_savings_kg": 6.8,
        "segments": [
            {
                "transport_type": "Bus",
                "origin": "Astana Left Bank",
                "destination": "Mega Silk Way Hub",
                "duration_minutes": 25,
                "price": 2.0,
                "vehicle_info": "Airport Express Line 10",
            },
            {
                "transport_type": "Taxi",
                "origin": "Mega Silk Way Hub",
                "destination": "Nursultan Nazarbayev Airport",
                "duration_minutes": 20,
                "price": 10.0,
                "vehicle_info": "Comfort+ Electric Yandex Taxi",
            },
        ],
    },
    {
        "id": "CAT-04",
        "origin": "Shymkent City Plaza",
        "destination": "Turkistan Khazret Sultan",
        "title": "Silk Way Heritage Express",
        "total_duration": "2h 10m",
        "co2_savings_kg": 18.0,
        "segments": [
            {
                "transport_type": "Train",
                "origin": "Shymkent City Plaza",
                "destination": "Turkistan Railway Station",
                "duration_minutes": 95,
                "price": 16.0,
                "vehicle_info": "Otyrar Express High-Speed",
            },
            {
                "transport_type": "CarShare",
                "origin": "Turkistan Railway Station",
                "destination": "Turkistan Khazret Sultan",
                "duration_minutes": 25,
                "price": 7.0,
                "vehicle_info": "CityShare Hyundai Elantra #KZ-551",
            },
        ],
    },
]
