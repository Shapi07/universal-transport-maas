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
python -m app.create_admin
python -m streamlit run app/main.py
```

Open http://localhost:8501. Public registration creates passenger accounts.
In the administrator dashboard, open **User Management** to assign the
operator role or suspend an account. Role or suspension changes end the
account's current sessions. The bundled demo users have no login credentials.
Authentication adds credential and session tables to the existing database.
Set `DATABASE_URL` before running both commands to use a separate SQLite file.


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