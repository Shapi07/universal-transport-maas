# 🚆 Universal Public Transport Booking System (MaaS Platform)

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React Native](https://img.shields.io/badge/React_Native-Expo-61DAFB?style=flat&logo=react&logoColor=white)](https://reactnative.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-SQLAlchemy-003B57?style=flat&logo=sqlite&logoColor=white)](https://www.sqlalchemy.org/)
[![Pytest](https://img.shields.io/badge/Tested_with-Pytest-0A9EDC?style=flat&logo=pytest&logoColor=white)](https://docs.pytest.org/)

An end-to-end Mobility as a Service (MaaS) platform that seamlessly integrates multiple modes of public transport—**Trains, Buses, Taxis, and Carsharing/Car Rentals**—into a unified booking and trip management system. 

The system features an automated **Dynamic Disruption Recovery** engine that automatically recalculates transfer connections and reschedules last-mile taxi or carsharing pickups when primary transport legs (e.g., trains) face schedule delays.

---

## 🌟 Key Features

### 1. Multimodal Route Search & Single Journey Pass
* **Cross-Modal Routing:** Combines train schedules, bus lines, and last-mile taxi/carsharing options into one continuous journey.
* **Unified Digital Pass:** Generates a single master QR code (`Single Journey Pass`) valid across all booking segments.
* **Carsharing / Car Rental Integration:** Users can reserve and unlock rental vehicles via Bluetooth/digital keys as an alternative to taxis.

### 2. Dynamic Disruption Recovery (Core Algorithm)
* **Auto-Rescheduling:** When a train or bus operator logs a delay, the system automatically shifts the connecting taxi/car rental pickup time forward.
* **$0 Penalty Policy:** Passengers are protected against cancellation or missed-connection fees caused by primary carrier delays.
* **Real-time Notifications:** Instant PUSH alerts update passengers on new pickup schedules and platform transfer guidance.

### 3. Dedicated Module Interfaces
* **Passenger Mobile Interface:** Route comparison, booking checkout, live ticket status, and emergency SOS & route-sharing capabilities.
* **Transport Operator Portal:** Timetable management, tariff configuration, capacity controls, and disruption logging.
* **Admin & Support Dashboard:** Role-Based Access Control (RBAC), refund processing, and an interactive **Live Disruption Simulator** for presentations.

---

## 🏗️ Technical Architecture & Stack

| Layer | Tech Stack | Description |
| :--- | :--- | :--- |
| **Backend Core** | Python 3.11+, FastAPI | Asynchronous REST API, routing logic & dynamic delay processing |
| **Database & ORM** | SQLAlchemy, SQLite (Dev) / PostgreSQL (Prod) | Structured schema for Users, Route Segments, Bookings, & Delay Logs |
| **Frontend / Mobile** | React Native (Expo) / Mobile Web | Modern, user-friendly mobile client interface |
| **Testing & Quality** | `pytest`, `pytest-asyncio` | Unit & integration tests for recovery algorithms and booking flows |
| **Deployment / DevOps** | Docker, Uvicorn, GitHub Actions | Containerized services ready for CI/CD integration |

---

## 📂 Repository Structure

```text
universal-transport-maas/
├── backend/
│   ├── app/
│   │   ├── api/            # API endpoints (routes, bookings, disruptions)
│   │   ├── core/           # Security, auth (RBAC), and global config
│   │   ├── db/             # SQLAlchemy database setup & migrations
│   │   ├── models/         # ORM database models
│   │   └── services/       # Disruption Recovery algorithm & business logic
│   ├── tests/              # Pytest test suite
│   ├── main.py             # FastAPI entrypoint
│   └── requirements.txt    # Python dependencies
├── mobile/                 # React Native / Expo mobile application
├── docs/                   # Architectural diagrams & specifications
├── .gitignore
└── README.md
```

---

## 🚀 Getting Started

### Web portal accounts

From the repository root, install the Python dependencies and create the
initial administrator with a new email address:

```sh
python -m pip install -r requirements.txt
python -c "from app.database import init_db, seed_db; init_db(); seed_db()"
python -m app.create_admin
python -m streamlit run app/main.py
```

Open http://localhost:8501. Public registration creates passenger accounts.
In the administrator dashboard, open **User Management** to assign the
operator role or suspend an account. Role or suspension changes end the
account's current sessions. Local demo accounts are provisioned automatically (see below).
Authentication adds credential and session tables to the existing database.
Set `DATABASE_URL` before running both commands to use a separate SQLite file.


### Spoken routes and tickets

Use the language switcher and choose **Read route aloud** or
**Read ticket aloud**. Docker includes eSpeak NG for local synthesis in
Kazakh, Russian and English. For a bare Python run, install eSpeak NG on
the server and make `espeak-ng` available on PATH or set
`LEZDEZHET_ESPEAK` to the executable's absolute path. For a portable
Windows copy, set `ESPEAK_DATA_PATH` to the directory containing
`espeak-ng-data` if the executable cannot find its voices. Without
eSpeak NG, playback uses a matching voice provided by the browser.

Search controls have visible labels, route and ticket steps are ordered
lists, and the QR has descriptive alternative text and a copyable code.

### Aktobe pilot data

The default local database is `data/lezdezhet_aktobe.db`. Seed it before
creating accounts to load synthetic Aktobe routes and prices in KZT.
The default itinerary runs from Central Market via Aktobe Station and
Aktobe-2 to the 11th Microdistrict. The schedule and fares are demo fixtures,
not carrier data. Set `DATABASE_URL` to an existing database if needed;
opening an older database does not convert its stored fare values.

### Pedestrian transfers with 2GIS

Configure the server environment and restart Streamlit:

```powershell
$env:DGIS_API_KEY = '<your 2GIS Routing API key>'
$env:DGIS_TRANSFER_POINTS_FILE = 'C:/path/to/transfer-points.json'
python -m streamlit run app/main.py
```

The points file maps timetable stop names to route names and their
`[latitude, longitude]` at that stop. Assign the actual alighting and
boarding points for each route. Synthetic example:

```json
{
  "Example interchange": {
    "Inbound bus route": [50.2800, 57.2000],
    "Outbound railway route": [50.2810, 57.2000]
  }
}
```

Matches ignore case and surrounding spaces. Keep the API key out of Git.
Search compares each available connection with the greater of the
configured 10-minute minimum and the estimated walk. Heavy luggage
multiplies the estimate by 1.25 and slower walking by 1.5, rounded up.
These are pilot assumptions and the walking-time option does not certify
step-free access.

Search shows the estimate source for each transfer. If Routing API is
unavailable or the request budget is reached, configured points use a
straight-line estimate. Transfers with missing or identical points use
the timetable minimum. Identical endpoint pairs are reused within each
search, with up to four Routing API requests per search.

### Simulated booking and QR passes

Choose a route in **Trip planner**, select **Book trip**, and confirm the
simulated payment. **My passes** displays the QR and a copyable pass
code. A single purchase reserves one seat on each segment. Demo capacities
default to 35 bus seats, 120 train seats and 4 taxi seats. The
`segment_capacities` table supports per-departure overrides.

In **User Management**, grant an operator the departures they validate.
The operator can select an assigned departure and paste the pass code or
enter it with a keyboard-compatible QR scanner. Passes issued by the
new checkout work across all segments of the booking. Earlier demo passes
remain viewable as booking history.

Cancellation releases reserved seats. Simulated refund rates are 100%
at least 24 hours before departure, 50% at least 2 hours before departure,
and 0% closer to departure. Completed journeys cannot be cancelled.

### Prerequisites
* **Python**: 3.11 or higher
* **Node.js**: 18.x or higher (for Mobile Expo frontend)
* **Git**: Version control

---

### 1. Backend Setup & Run

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Shapi07/universal-transport-maas.git
   cd universal-transport-maas/backend
   ```

2. **Set up a Python Virtual Environment:**
   * **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   * **Linux / macOS:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run Unit Tests:**
   ```bash
   pytest
   ```

5. **Start the FastAPI Backend:**
   ```bash
   uvicorn main:app --reload --port 8000
   ```
   * Access API Documentation (Swagger UI): `http://127.0.0.1:8000/docs`

---

### 2. Mobile App Setup (React Native / Expo)

1. **Navigate to the mobile directory:**
   ```bash
   cd ../mobile
   ```

2. **Install Node modules:**
   ```bash
   npm install
   ```

3. **Start the Expo Development Server:**
   ```bash
   npx expo start
   ```
   * Scan the displayed QR code using the **Expo Go** app on iOS or Android.

---

## ⚙️ CI/CD & DevOps Guidelines

* **Main Branch Policy:** `main` is protected. All updates should go through Feature Branches and Pull Requests (PRs).
* **Database Migrations:** Development uses SQLite (`maas_dev.db`). For staging/production, configure `DATABASE_URL` for PostgreSQL.
* **Environment Variables:** Copy `.env.example` to `.env` and configure local parameters before starting services.

---

## 📊 Industry Reference & Benchmarking
* **Multimodal Routing:** Inspired by *Citymapper* & *Google Maps*.
* **Disruption Recovery & Last-Mile:** Inspired by *Uber*, *Grab*, & *DiDi*.
* **Smart Ticketing:** Inspired by *Fairtiq* & *SBB Mobile*.

---

## 📝 License & Project Attribution
Developed as part of the University Capstone Project for the **Universal Public Transport Booking System**.

### Sprint 1 / M2 foundation

`init_db()` creates missing tables, backfills legacy `bookings.segments_json`
into ordered `booking_segments`, and seeds missing Aktobe demo data. It does
not delete existing users or bookings. Invalid/missing legacy route IDs stop
migration with an error instead of silently dropping a leg. The legacy JSON
column remains for migration compatibility; checkout/recovery use relational
legs. Back up an existing database before upgrading.

The local demo uses these accounts (all share password `LezdeZheT-demo-2026!`):

| Role | Email |
| --- | --- |
| Passenger | passenger@demo.lezdezhet.test |
| Operator | operator@demo.lezdezhet.test |
| Admin | admin@demo.lezdezhet.test |

These are public demo credentials, not production accounts. Set
`LEZDEZHET_DEMO_SEED=0` before initialization on a non-demo deployment.
Disabling seeding does not remove previously created demo users. Use a separate
clean database for non-demo deployments, rather than exposing the demo database.
Seeding preserves passwords, suspension, edited fares/capacities, and explicit
operator assignment changes. Missing capacities are repaired. The six synthetic
routes are initially scheduled for the next day at 08:00 Asia/Aqtobe; repeated
startup does not move existing departures or passenger bookings into the future.
Stored timestamps are UTC; UI times use Asia/Aqtobe (UTC+5).

Operators can edit fares/capacities and report delays/cancellations only for
assigned departures. The service layer repeats these checks. Admins can force
full simulated refunds. System audit events record actor, action, target and
UTC timestamp (displayed in Aktobe time), without storing QR bearer payloads.

Disruption recovery changes booked leg pickup times, preserving published
route departure/arrival times. A missed bus/train or cancelled taxi is moved to
an available same-mode departure on the same origin/destination pair; a usable
taxi leg can be shifted for the affected booking. No replacement means an
explicit `missed_connection` state and assistance warning, never a fabricated
confirmed connection. Both outcomes show **0 KZT** rebooking penalty. Valid
unaffected legs retain their master QR; validation rejects missed/cancelled legs.
This is synthetic schedule recovery, not a real taxi dispatch integration.

Run all regression tests with `python -m pytest -q tests`. They include legacy
migration, SQLite foreign keys, fresh/partial seeding, operator scoping, audit
logging, failed-payment rollback, concurrent seat allocation, connection
recovery, localization and Streamlit booking/refund screens.


## Sprint 2: dated search and read-only API

The Streamlit planner accepts an Aktobe departure date/time, luggage and slower
walking options, and duration/price/departure sorting. Search excludes cancelled
and full departures, accounts for delays, and supports midnight transfers. The
selected date bounds the first departure; onward legs may arrive the next day.
Times shown in cards include the date and use Asia/Aqtobe (UTC+5).

Run the shared-service API from the repository with dependencies installed:

```powershell
python -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

`/docs` documents `GET /health`, `GET /api/stops`, and `GET /api/routes`.
Route queries require `origin`, `destination`, and `departure_date=YYYY-MM-DD`.
Optional `departure_time=HH:MM` is local Aktobe time. `sort_by` accepts duration,
price or departure; `max_transfers` accepts 0–2. Responses use explicit UTC
timestamps plus local display strings. These public endpoints expose timetable
search only, not passenger accounts or booking mutations.

2GIS acceptance currently uses mocked responses and offline fallback: success,
infeasible transfers, timeout, malformed responses, missing key and luggage/
mobility margins. Without a key and verified interchange coordinates, live
pedestrian accuracy is not verified. Cards explicitly identify estimate sources.

High contrast and language settings persist across sign-out. Speech controls
have 44px minimum targets and inherit the selected contrast setting. Automated
UI tests cover language switching, contrast persistence, checkout, QR issuance
and refunds. Native Edge shows labelled search inputs and transfer details.
NVDA end-to-end acceptance is still pending: the installed OneCore voice reports
unsupported English during this run; do not treat AX-tree inspection as spoken
output verification. The seed performance test checks <200ms locally without
external requests, not the 100-concurrent-session requirement.
