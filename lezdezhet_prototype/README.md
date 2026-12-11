# 🚆 LezdeZheT (ЛездеЖет) - Universal Public Transport Booking System (MaaS)

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-green.svg)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32+-red.svg)](https://streamlit.io)
[![Tests](https://img.shields.io/badge/pytest-Passing-brightgreen.svg)](https://pytest.org)

**LezdeZheT** ("Reach Quickly" in Kazakh) is a full-stack **Mobility-as-a-Service (MaaS)** platform prototype uniting **Trains, Buses, Taxis, and Car Sharing** under a unified Single Journey Pass.

---

## 🌟 Key Capabilities & Architectural Highlights

1. **Unified Single Journey Pass:**
   - Multi-leg itineraries combined into a single master QR code (`qr_hash`).
   - Acts as an intercity rail ticket, municipal bus pass, taxi voucher, and **digital key to unlock car sharing vehicles**.

2. **Dynamic Disruption Recovery Engine (`services/disruption.py`):**
   - Automatically detects schedule perturbations (e.g. +30 min train delay).
   - Dynamically shifts downstream connecting taxi or car-share pickup times to preserve passenger transfer feasibility.
   - **Strict Surcharge Invariant:** The master pass price `Booking.total_price` never changes; $0.00 penalty or surge pricing is charged to the passenger.

3. **Multi-Role Neo-Brutalist Web Application (Streamlit):**
   - High-impact **Neo-Brutalism UI design language** featuring high-contrast stark borders (`3px solid #000`), hard offset drop shadows (`5px 5px 0px #000`), tactile hover physics, and cyberpunk monospace telemetry font accents (`Space Grotesk` & `JetBrains Mono`).
   - **👤 Passenger UI:** Multimodal route search, 1-click single pass checkout, physical boarding pass / punchcard-style master ticket with scannable QR token, dynamic disruption alert banners, and car sharing keyless vehicle unlocking.
   - **🛠️ Transport Operator UI:** Chunky real-time operational metric boxes, perturbation logger, and instant downstream connection protection.
   - **⚡ Admin Portal & Disruption Simulator:** **1-Click Disruption Simulator** displaying high-contrast comparative Before / After readout cards alongside complete database audit logging.

4. **FastAPI REST API:**
   - Clean endpoints for bookings, routes, disruptions, car share unlocking, and live simulations.

---

## 📂 Project Structure

```text
lezdezhet_prototype/
├── app.py                      # Interactive Streamlit multi-page UI
├── requirements.txt            # Python dependencies
├── README.md                   # Setup guide and documentation
├── backend/
│   ├── main.py                 # FastAPI REST API endpoints
│   ├── database.py             # SQLAlchemy SQLite engine & session management
│   ├── models.py               # Normalized ORM entities (User, Booking, Route_Segment, Disruption_Log)
│   ├── schemas.py              # Pydantic v2 validation schemas
│   └── services/
│       ├── disruption.py       # Dynamic Disruption Recovery Engine
│       └── seed.py             # Automatic dummy data populator & catalog
└── tests/
    └── test_disruption.py      # Pytest unit tests for recovery algorithm & price invariant
```

---

## 🗄️ Database Schema (`models.py`)

1. **`User`**:
   - `id`: Integer (PK)
   - `email`: String (Unique)
   - `role`: String (`Passenger`, `Operator`, `Admin`)
   - `name`: String

2. **`Booking` (Single Journey Pass)**:
   - `id`: Integer (PK)
   - `user_id`: Integer (FK -> `User.id`)
   - `status`: String (`Active`, `Completed`, `Cancelled`)
   - `total_price`: Float
   - `qr_hash`: String (Unique master pass token)
   - `booking_reference`: String (e.g. `LZD-74921`)

3. **`Route_Segment`**:
   - `id`: Integer (PK)
   - `booking_id`: Integer (FK -> `Booking.id`)
   - `transport_type`: String (`Train`, `Bus`, `Taxi`, `CarShare`)
   - `departure_time`: DateTime
   - `arrival_time`: DateTime
   - `price`: Float
   - `status`: String (`Scheduled`, `Delayed`, `Rescheduled`)
   - `origin`: String
   - `destination`: String
   - `vehicle_info`: String

4. **`Disruption_Log`**:
   - `id`: Integer (PK)
   - `segment_id`: Integer (FK -> `Route_Segment.id`)
   - `delay_minutes`: Integer
   - `reason`: String
   - `created_at`: DateTime

---

## 🚀 Quickstart Setup & Execution

### 1. Install Dependencies
```bash
pip install -r lezdezhet_prototype/requirements.txt
```

### 2. Run the Unit Test Suite (Pytest)
Verify the Dynamic Disruption Recovery algorithm and price invariant:
```bash
python -m pytest lezdezhet_prototype/tests/test_disruption.py -v
```

### 3. Launch the Streamlit Frontend UI
```bash
streamlit run lezdezhet_prototype/app.py
```
Open your browser at `http://localhost:8501`.

### 4. (Optional) Run the FastAPI Backend Server
```bash
python -m uvicorn lezdezhet_prototype.backend.main:app --reload --port 8000
```
Interactive API documentation is accessible at `http://localhost:8000/docs`.

---

## 🧭 Step-by-Step Demonstration Walkthrough

### 1. Key Evaluation Feature: 1-Click Disruption Simulator
1. In the sidebar, select **"⚡ Admin Portal & Disruption Simulator"**.
2. Click the prominent primary button: **"🚀 Simulate 30-Min Train Delay for Active Booking"**.
3. Observe the **Live Before / After Timeline Comparison**:
   - **Train Segment:** Arrival shifts from `11:30` to `12:00` (Status: `DELAYED`).
   - **Connecting Taxi Segment:** Pickup automatically shifts from `11:45` to `12:15` (Status: `RESCHEDULED`).
   - **Transfer Buffer Preserved:** The 15-minute transfer window is maintained.
   - **Price Invariant:** Master ticket remains exactly **`$33.00`** ($0 penalty).
4. Review the **Disruption Log** under the System Audit Log tabs.

### 2. Passenger View & Live Ticket Banner
1. Switch to **"👤 Passenger UI Dashboard"** in the sidebar.
2. Select account **"Alice Nurmaganbet"**.
3. Click the **"🎟️ Active Trips & Live Ticket"** tab:
   - Notice the purple **Disruption Alert Banner** informing the passenger that their connecting taxi pickup was updated with guaranteed transfer at $0 extra charge.
   - View the **Master Single Journey Pass** with its scannable QR code.

### 3. Car Sharing Keyless Vehicle Unlock
1. In Passenger view, switch account to **"Bob Kenesov"**.
2. Under **"Active Trips & Live Ticket"**, locate the CarShare leg (**Anytime Drive VW Polo**).
3. Click **"🚗 Unlock Vehicle via Master QR Pass"**.
4. The system validates `qr_hash` as the digital key, triggers celebration balloons, and displays:
   `Vehicle doors unlocked and immobilizer disarmed!`

### 4. Operator Disruption Desk
1. Switch to **"🛠️ Transport Operator UI"**.
2. Select any active route segment, choose a delay duration and perturbation reason, and click **"Submit Delay"**.
3. All connecting downstream passengers are automatically rescheduled in real-time.
