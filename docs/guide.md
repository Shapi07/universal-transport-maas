# LezdeZheT technical guide

[Back to the project](../README.md) · [Verification](#verification)

## Run locally (PowerShell, Python 3.11+)

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

For the passenger, operator and admin interface use Node 24 in another terminal.

```powershell
cd web
npm ci
npm run dev
```

Open http://localhost:3000. The default backend is http://127.0.0.1:8000.
For a different API host set LEZDEZHET_API_URL before starting or building Next.js.
Run `npm test`, `npm run build` and `npm start` in web to check and serve a production build.

For the previous Streamlit interface use a separate terminal in the root directory.

```powershell
$env:LEZDEZHET_API_URL = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe -m streamlit run app/main.py --server.port 8501
```

Open http://localhost:8501. API documentation: http://localhost:8000/docs.
`streamlit run app.py` is an equivalent root entry point for the same UI.
The frontend needs the running API; it never falls back to direct DB access.

Or run all services with persistent SQLite storage:

```powershell
docker compose up --build
```

## Structure

- `app/api.py`: authenticated REST endpoints and public timetable search.
- `app/schemas.py`: validated request/response DTOs (no password hashes).
- `app/client.py`: UI HTTP client; bearer token stays in Streamlit session state.
- `app/main.py`, `app/views/`: one passenger/operator/admin Streamlit interface.
- `app/models.py`, `app/database.py`: single ER schema, migration, idempotent seed.
- `app/services/`: authorization, checkout/refunds, recovery, audit, routing.
- `tests/`: service, REST, transactional and Streamlit-through-REST tests.
- `data/`: runtime SQLite DB, ignored by Git. No shipped pre-populated databases.

The obsolete `lezdezhet_prototype/`, duplicated source dump, unused JSON seed,
compiled Python caches and old database artifacts have been removed from Git.
The maintained seed is `app/database.py`; legacy code remains in Git history.

## Startup, demo accounts and data

FastAPI startup calls `init_db()`, which creates tables, migrates old JSON legs,
and idempotently seeds missing demo data. `seed_db()` can safely be repeated;
it preserves existing credentials, suspensions and explicitly revoked grants.
Set `LEZDEZHET_DEMO_SEED=0` on the backend to disable demo provisioning.
Default DB: `data/lezdezhet_aktobe.db`; override using `DATABASE_URL`.

Local demonstration accounts (all use `LezdeZheT-demo-2026!`):

| Role | Email |
| --- | --- |
| Passenger | passenger@demo.lezdezhet.test |
| Operator | operator@demo.lezdezhet.test |
| Driver | driver@demo.lezdezhet.test |

These are synthetic public demo credentials; keep this demo on localhost.
Passwords are hashed with Argon2id. No arbitrary-role public registration.

Synthetic routes cover Central Market → Aktobe Station → Aktobe-2 → 11th
Microdistrict (850 KZT), Batys-2 and Airport. Departures are seeded for the next
local day at first initialization; startup does not move existing schedules.
Capacity and operator grants are seeded too. Storage is UTC; UI displays
Asia/Aqtobe (UTC+5). Search defaults to the next available departure date.

## M2 behavior

- Relational `BookingSegment` contains ordered legs and booking-specific pickup
  times. `segments_json` remains only as an additive legacy migration column;
  search, checkout and recovery do not read it at runtime.
- Simulated checkout validates fare, capacity and connections atomically. A
  unique checkout reference makes retries idempotent. One master QR covers all legs.
- Delay/cancellation recovery updates booked pickup times and capacity-checked
  alternatives without changing published departure/arrival schedules. Missed
  connections are flagged for assistance; passenger view shows old/new times
  and **No Extra Fee (0 KZT)**, without claiming an unconfirmed replacement.
- Passenger cancellation and admin forced refunds are simulated and audited.
- Operators can edit fares/capacities, report disruptions and validate QR passes
  only for assigned departures. API and services both enforce authorization.
- Admin manages non-admin roles, suspension, grants, bookings and audit events.
- API derives passenger identity from the session, never from a submitted user ID.
  Revoked/suspended sessions are rejected on every protected request.

## Walking estimates and accessibility

No 2GIS dependency or key is used. OSRM requests use
`https://router.project-osrm.org/route/v1/foot/...`, bounded timeouts and a
per-search request cap. Importantly, the public URL returned `mode=driving` in
our live Aktobe check. The application requests step metadata and accepts only
walking/foot responses; car or malformed responses trigger Haversine fallback
(1.3 detour factor, 75 m/min). It never presents car travel time as walking time.

Built-in Aktobe coordinates are approximate demo stop centres, not surveyed
entrances. Same-stop transfers use a ten-minute minimum. Intercity boarding requires at least 30 minutes.
For separate entrances, set backend `OSRM_TRANSFER_POINTS_FILE` (or
`TRANSFER_POINTS_FILE`) to JSON `{ "Station": { "Route name": [lat, lon] } }`.
`OSRM_OFFLINE=1` disables external calls. Heavy luggage multiplies the minimum
by 1.25; reduced mobility by 1.5. Result cards explicitly label estimate sources.
Real pedestrian accuracy remains unverified without surveyed entrances.

KZ/RU/EN labels, high contrast, semantic route lists, polite disruption regions,
compact 136px QR with descriptive alt and boarding times, visible luggage/
mobility controls, and 44px minimum control targets are included. Cancellation
copy describes the refund. There is no eSpeak, generated audio or playback UI.
Automated semantics checks do not certify WCAG or NVDA usability. Manual
multilingual NVDA traversal and mobile/contrast audit remain acceptance work;
Windows accessibility settings and Narrator are not required or changed.

## Verification

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider tests
```

Tests cover fresh/idempotent seeding, foreign keys, receipt-failure rollback,
recovery, immutable published schedules, operator scoping, session revocation,
audit events, QR, refunds, OSRM malformed/non-walking/timeout fallback, dated
search and UI workflows through the real ASGI REST boundary.
The local seeded core REST latency check requires <200ms for search, bookings,
checkout, audit, validation, disruption and cancellation; it excludes password
hashing and external routing. It is not a 100-concurrent-user load test.

### Browser smoke test

On Windows, install Microsoft Edge and start Next.js with `npm run dev` in `web/`. In another PowerShell terminal at the repository root, run the following commands. The test sends API calls to FastAPI TestClient with temporary SQLite storage.

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
$env:WEB_TEST_PORT = "3000"
.\.venv\Scripts\python.exe web/tests/browser.py
```

## Data sources and implementation history

The following notes describe successive snapshots. Earlier instructions for **Aktobe buses** refer to the Streamlit interface. The current Next.js client uses MapLibre GL JS and local WebP tiles, with a Leaflet fallback. City checkout arrived in Sprint 2.5.

## Sprint 2.1 — Aktobe city buses

Sign in as a passenger and open **Aktobe buses**. Try ЖК Сункар → Аэропорт
with one transfer (46 → Автовокзал Сапар → 8). Set the limit to zero to
check the direct-only result.

Startup imports missing route patterns from `app/aktobe.json`. GET
`/api/city/routes` lists the sources and ordered stops for 8, 15, 22, 24 and 46.
GET `/api/city/plan` accepts exact stop names as origin and destination and
max_transfers (0–2). It minimizes transfers, then stop count, not travel time.

This snapshot follows the linked 2GIS patterns, including Тлеу батыр for 15
and АЗХС for 22 where other listings disagree. The 106 distinct names are
transfer hubs by name only. Platforms and walking distances are unverified.
80 KZT per boarding is an estimate. No scheduled departures, seat inventory
or valid tickets are inferred from the patterns. This initial snapshot predates city checkout.

## Sprint 2.2 — original bus map snapshot

Under Aktobe buses, choose Your journey or a route number. Pan, zoom and
hover over markers. Orange markers indicate changes on the selected journey.
CARTO background tiles require internet and WebGL. The text itinerary,
unmapped stop list and source links are available separately.

[app/aktobe_osm.json](../app/aktobe_osm.json) is a local reference dataset
© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright),
distributed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
Extracted via OSM API 0.6 on 2026-12-13 within 57.10–57.26 E, 50.22–50.38 N.
Each entry retains its OSM object and label. Matching includes local aliases.
In the original snapshot 64 named hubs use one representative transit node, not a guaranteed boarding
side. The airport uses a terminal outline vertex (way 150023603, node
1629634090). Lines join consecutive mapped stops only, not road geometry.
41 names lack a match. Review aliases and direction-specific platforms before
using these coordinates for walking estimates.

## Sprint 2.3 — directional road and transfer estimates

Open Aktobe buses and choose ЖК Сункар → Пятак with one transfer.
Select Автовокзал Сапар under Map view to zoom to the walking estimate.
ЖК Сункар → Аэропорт uses the same mapped point on both legs.

- `app/city_points.json` keys are route number / zero-based position in
  `app/aktobe.json`. Keep the files in sync when changing stop order.
  Individual sources include [Bustime](https://busti.me/aktobe/), OSM
  and [UrbanPlaces](https://urbanplaces.su/kz_aktyubinskaya-oblast/aktobe/card-70000001082881636-madikonur).
  91 names have transit references, 14 are tentative aliases or landmarks.
  Магазин Арай is missing. Source links and approximate labels are in the UI.
- `app/city_paths.json` contains 251 of 257 directed road sections plus
  same-hub walking estimates. Derived from © OpenStreetMap contributors
  under [ODbL 1.0](https://www.openstreetmap.org/copyright).
  Rebuild with `python scripts/build_city_paths.py INPUT_DIRECTORY` using
  OSM API 0.6 map extracts named osm-*.json covering the bounds above.
  No routing API or key is needed at runtime.
- The graph uses road class, access and one-way tags. Turn restrictions,
  temporary closures and actual operator tracks are unverified. Walking
  estimates include short connectors to nearby graph nodes and may include
  streets without surveyed sidewalks. No accessibility guarantee.
- /api/city/plan returns start_index per leg and walks per transfer.
  A null distance means unknown, zero means coincident reference points.
  Minutes are rounded up at 75 m/min. The planner still prioritizes
  transfer count and stop count. There is no timetable feasibility check.

## Sprint 2.4 — location, addresses and journey preferences

Install the updated requirements (Streamlit components v2). In Aktobe buses
choose a stop, address or a one-time browser position for departure. Location
requires HTTPS or localhost and an explicit click. The app sends coordinates
to the planning backend in a POST body and does not write them to the DB.
Switch back to Stop or sign out to clear the selection. No external geocoder.

Try Абилкайыр Хана 10 → Абилкайыр Хана 101А. The local index contains
21,545 street / house entries with OSM aliases where available. Building
centres are approximate. Rebuild with
`python scripts/build_addresses.py INPUT_DIRECTORY` from the same OSM
extracts as Sprint 2.3. The address database is derived from
[OpenStreetMap contributors](https://www.openstreetmap.org/copyright)
and distributed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

POST /api/city/journey accepts start/end stop names or origin/destination
coordinates [longitude, latitude], max_transfers (0–2) and priority.
Each coordinate selects up to five distinct mapped stops within 2 km.
Fastest minimizes elapsed time, cheapest (UI default) minimizes boarding
fares then time, comfortable minimizes boardings then walking minutes then time.
The original GET /api/city/plan retains its existing stop-count ranking.

Estimates assume 18 km/h, 25 seconds per stop, 500 m where a road section is
missing, 5 minutes waiting per boarding and 5 minutes per unknown transfer.
Initial and final walking use 1.3 times straight-line distance at 75 m/min.
Times do not reflect real departures, traffic or verified accessible paths.

## Sprint 2.5 — estimated bus timetable and demo passes

In Aktobe buses open All bus schedules and upcoming arrivals. Select a route
for three upcoming estimates per stop. Search a journey, choose a boarding
time, expand each leg for its stop times and confirm simulated payment.
Open My passes for the QR. Only this demo's assigned operator can validate it.
No tickets are issued by operators, no money moves and there is no GPS feed.

24kz approximate daily windows and ranges (not verified operator GTFS):
[8](https://www.24kz.ru/aktobe/route/319/),
[15](https://www.24kz.ru/aktobe/route/304/),
[22](https://www.24kz.ru/aktobe/route/331/),
[24](https://www.24kz.ru/aktobe/route/309/),
[46](https://www.24kz.ru/aktobe/route/332/).
Termini differ especially on 15, 22 and 46. Apply only the approximate
service window to the local ordered stop patterns. The model uses 15, 20 or
30 minute headways, travel estimates from Sprint 2.4, and at least ten
minutes to transfer. The latest origin departure is bounded by the published
window. Stop times may extend beyond it. No holiday exceptions are known.
The route ranking precedes schedule selection. Times use Asia/Aqtobe.

GET /api/city/arrivals?number=8 and POST /api/city/timetable are read-only.
POST /api/city/bookings requires passenger authentication and a checkout UUID.
Startup creates `city_rides`. Trip and StopTime are populated lazily when booking.
A city ride maps a trip and ordered position range to a standard route segment.
The standard settlement, booking legs, QR checking, cancellation and refund
policy apply. Seat loads count overlapping sections of a simulated departure.


## Sprint 2.6 — web client

The default screen previews a city trip. Choose a stop or enter a street and house number.
Location is opt-in. Bus routes and walking estimates use the same data as Sprint 2.5.
Dashed bus sections denote estimates. Rebuild web/public/aktobe.svg with
`python scripts/build_web_map.py INPUT_DIRECTORY` using the Sprint 2.3 OSM extracts. Then run `node build-tiles.mjs` from `web/` and include the generated `public/tiles` directory and `app/tiles.json` in the build. Tile URLs include the source version for browser caching. Bump the format version in the generator when changing the encoding or projection.
Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL.
Demo trains and taxis are seeded offers with schematic connectors. A combined demo
itinerary is available in both modes. No dispatch, carrier sale or real charge occurs.
The API creates future demo departures on restart if the previous ones have elapsed.
Bookings use the existing user account. The browser stores its token in sessionStorage.
The header opens timetables and tickets. Staff sign-in opens the corresponding workspace.
Use a private local instance for demo accounts. Keep private credentials and passenger records out of Git.

## Sprint 2.7.1 — on-demand taxi demo

Choose Taxi, then a stop, address, browser location or pickup pin. The dashed line is schematic. POST /api/taxi/quote estimates distance from local coordinates with a 1.3 detour factor, rounded up to 0.1 km. Allow five minutes for pickup and 30 km/h for travel. Economy is 350 + 90 KZT/km and Comfort is 500 + 120 KZT/km, rounded up to 10 KZT. These are synthetic rates without live traffic or driver dispatch.

POST /api/taxi/bookings requires a passenger token, tariff, expected_total and unique checkout_id. Pickup is calculated again at checkout. The ticket keeps endpoint labels, not precise GPS coordinates. The combined itinerary still uses scheduled demo departures. Restart FastAPI to create the taxi_rides table.

## Sprint 2.7.2 — intercity rail demo

In the Next.js planner open Train → Intercity. GET /api/rail shows seven simulated service days starting tomorrow in Aktobe time. Reference times come from [692Х to Atyrau](https://poezdato.net/raspisanie-poezda/692--aktobe--atyrau/) and [206Ц to Astana](https://poezdato.net/raspisanie-poezda/206--aktobe--nur-sultan/). These are illustrative snapshots. Actual running days and times vary. There is no live railway provider integration.

POST /api/rail/bookings accepts number, day, coach (open or coupe), expected_total and checkout_id. Each coach class has separate synthetic capacity. The QR pass and cancellation follow the existing demo booking rules. The suburban and combined options retain their original demo segments.

## Sprint 2.7.3 — a single pass to the train

In Train → Intercity select a train and coach, then enable “Include station transfer”. Choose a city stop and taxi class. POST /api/connections plans backwards from the selected departure, allowing 30, 45 or 60 minutes for boarding and at least 10 minutes between a bus and a taxi. Options cover direct buses to the station, direct taxis, and one feeder bus plus taxi. They are ordered by total simulated fare. Within a mode the planner favours later starts, preferring a mixed journey cheaper than the direct taxi when possible.

POST /api/connections/bookings rechecks the choice and fare before committing all legs under one QR pass. Restart FastAPI to create connection_receipts. Timetables, taxi availability and fares remain demo estimates.

## Sprint 2.8 — passenger updates

With a passenger signed in, the visible Next.js tab checks bookings every 15 seconds and on return to the tab. Open My passes for a schedule-based countdown, transfer status and changed times. Refresh manually after a network error. These are in-app updates only, without GPS tracking or background push. For an intercity connection, recovery keeps the 30-minute boarding margin and does not automatically change travel day or coach class. If no replacement is available, contact the operator. QR validation remains per confirmed leg.

## Sprint 2.9.1 — fifteen demo bus lines

The ten added patterns (7, 14, 16, 20, 27, 28, 40, 45, 48 and 51) use outbound and return sequences from local [Bustime](https://busti.me/aktobe/) snapshots. Individual URLs are stored in [aktobe.json](../app/aktobe.json). The zero-based turn index marks the common terminus. Shared coordinates reuse existing hub names. Platform suffixes distinguish adjacent positions in the demo and are not official signs.

[Line 51](https://busti.me/aktobe/bus-51/) runs between 8-й микрорайон and Анвар (с. Каргалинское) in this dataset. [Yandex Maps](https://yandex.kz/maps/ru/20273/aktobe/stops/3112798431/) and [24kz](https://www.24kz.ru/aktobe/route/336/) show different patterns. This is an illustrative snapshot, not confirmation of current service. The ten new lines use simulated departures every 20 minutes from 06:30 to 21:30 and an estimated fare of 80 KZT.

Across 16 lines there are 896 ordered stop positions, 860 with coordinates. The graph connects 838 spans, including 17 across unmapped stops. Five spans use direct dashed connectors on lines 7, 45, 46 and 51. The map covers 57.02–57.42 E and 50.18–50.38 N. Geometry is derived from © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under ODbL, with partial coverage at the edges. Rebuild roads and map using the scripts above with the expanded extracts. Restart FastAPI to seed missing patterns without resetting prior bookings.

## Nearby stops and correction to line 51

Line 51 follows the supplied 55 positions from Областная больница to Кызылжарская средняя школа. No reverse pattern was provided. The 84 positions of 51А form a loop from 4-микрорайон. Repeated labels are intentional. Existing tickets retain their historical trips. These sequences could not be independently verified in 2GIS. Timetables are estimates. Coordinates cover 43 and 62 positions respectively, including estimated matches.

The Next.js Stops near me button uses opt-in browser coordinates locally. It groups boarding points by exact name and coordinates, excludes final arrivals, and shows the next stop per direction. The separate address-to-address planner can send positions to FastAPI. The directory is incomplete and distances are approximate.

### Walking to a stop

Stops near me loads /footpaths.json on demand. Local A* searches an OpenStreetMap extract. Connectors to the nearest mapped node (up to 60 m) are approximate and may cross obstacles. The limit is 4 km on the graph, at 75 m/min. When there is no path, the list still shows straight-line distances. Regenerate the graph with scripts/build_city_paths.py and the same OSM extracts as the city map. Graph data © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright).

[34 positions awaiting coordinates](stops-to-verify.md). The [2025 study](https://vestnik.arsu.kz/index.php/hab/article/download/629/528/2919#page=3) records a return trip on 51. Do not reverse the forward stops to create a booking pattern.

### Taxi pickup and route continuity

The browser stores a home shortcut only on request, scoped by account ID. Remove it on shared devices. Standalone taxi bookings retain pickup coordinates and optional entrance in taxi_pickups. The passenger sees these details on their own pass. The app does not dispatch a driver. Rebuild app/drive.json.gz with scripts/build_city_paths.py. The graph uses OpenStreetMap data under ODbL.

Bus geometry keys of the form 51/35>40 refer to a span between two indexed points. The web map marks skipped stops and missing road geometry with dashes. Missing endpoint coordinates are never fabricated.

### Sprint 2.9.4 · Driver demo

Open two separate tabs. In the first, sign in as a passenger and book a new standalone taxi. In the second, sign in as driver@demo.lezdezhet.test using the public demo password in the README. The driver dashboard loads automatically. Rail transfers and legacy bookings are excluded.

The web dashboard checks for offers every five seconds while visible. Requests expire ten minutes after the planned pickup. Offers show price, time and distance. Only the assigned driver can advance the ride. The passenger can cancel for a full simulated refund until the driver starts the ride, including when no driver accepted. Completed rides contribute the full simulated fare on the Aktobe calendar date of completion. No location tracking, payments or real dispatch occur.

The driver API uses GET /api/driver and POST /api/driver/{booking_id}/{state}. States progress from waiting to accepted, arrived, riding and completed. The server serializes claims in SQLite and audits each transition. The Streamlit client includes a compact dashboard with manual refresh.

### Sprint 2.9.5 · Weekly rail board

Choose a date and one of the four destinations. The board lists departures in Aktobe time, including the next-day arrival date. Times for [034Т to Almaty-1](https://rasp.yandex.ru/all-transport/aktobe--almaty) and [007Р to Oral](https://rasp.yandex.ru/all-transport/aktobe--uralsk) are reference snapshots. The seven daily repetitions are simulated even for services running on alternate days.

Set boarding_minutes to 30 (default), 45 or 60 in both the preview and purchase. The mixed option schedules taxi pickup ten minutes after the bus arrives. station_minutes is the actual wait before the train. It may be longer when buses end early. The selected margin is checked again at checkout.

### Sprint 3.0.4–3.0.5 · Interactive stops and demo movement

On a selected city itinerary click a mapped stop or use the Stops selector while Layers is enabled. The card shows the next stop and up to three local estimated arrivals for each matching route at the same platform. It refreshes once a minute. Choose From here or To here to replan.

The Demo control pauses and resumes the accelerated preview. Buses follow their selected legs and pause at mapped stops. The taxi preview follows the displayed route, including approximate connectors when road geometry is unavailable. These markers loop independently of the booking clock and driver status. No live vehicle locations are used. Reduced-motion preferences start the preview paused.

### Location on startup

On the passenger screen the browser requests a single location fix after session restoration. Guests and passengers can allow it or choose stops manually. The automatic lookup compares coordinates to the local platform directory and computes the walk in the browser. It does not track the user in the background or send the fix to the server. Choosing a location explicitly as a trip endpoint is a separate action. Localhost or HTTPS is required.
