# LezdeZheT project memory

Updated: 2026-12-11. Source: user instructions in this chat and local checks.

## Accepted scope
- Local transport application for Aktobe, Kazakhstan.
- Repository: https://github.com/Shapi07/universal-transport-maas
- Registration, login, roles, route search with transfers, and QR tickets.
- Free OSRM walking estimates with explicit offline fallback; no paid key dependency.
- Kazakh, Russian, and English accessible search/ticket text. Latest instruction removes all in-app audio.
- User requested Ponytail, Graphify, and Addy Osmani agent-skills for development.

## Current state and evidence
- Checkpoint commit: `ed2b165f` (original Streamlit prototype and all prior WIP).
- M2 implementation: relational BookingSegment legs with additive legacy JSON
  backfill; foreign keys and ordered-leg constraints; booking-specific recovery.
- Route departure/arrival schedules stay unchanged during delay handling.
  Same-mode replacements are capacity checked; unresolved connections are flagged.
- Startup seeds usable local demo roles, Aktobe routes, capacities and grants.
  Explicit grant revocations, existing credentials and suspensions are preserved.
- Operator mutations require assignment checks in services and UI. General audit
  events cover account changes, fares/capacities, disruption reports, refunds and
  QR validation. Admin has a forced simulated refund and audit view.
- UTC storage; Asia/Aqtobe (UTC+5) display. Demo setup is documented in README.
- Full pytest run: 27 passed on 2026-12-10. Authorization mutation was caught by
  the regression test, then the original service was restored.
- NVDA route/transfer/QR end-to-end testing remains unfinished; pytest is not
  screen-reader verification. Original spec: user-provided F29JL_Group10.pdf.
- M2 and reference commits were pushed; main verified at `6540d4e8`.

## Verification
From the repository in PowerShell:
```powershell
$env:PYTHONPATH=(Resolve-Path ../lez-deps).Path
$env:PYTHONDONTWRITEBYTECODE='1'
python -m pytest -q --tb=short -p no:cacheprovider tests
```

## Persistent code map
Pre-M2 snapshot (stale after this implementation): Graphify 0.9.129 built 343 nodes, 850 edges, and
12 communities from 30 code files. A query for routing/transfers/booking
returned the expected service modules and Booking model. Report and HTML
were generated; community names remain automatic placeholders.
The code-only scan skipped 9 documents and 4 images. Database files and
installed skills were excluded. Semantic indexing of the PDF is not done.

Graphify is installed separately in `../graphify-env`; source in `../graphify`.
Build/update the local code graph from this repository:
```powershell
$env:GRAPHIFY_QUERY_LOG_DISABLE='1'
../graphify-env/Scripts/graphify.exe extract . --code-only --max-workers 2
../graphify-env/Scripts/graphify.exe query 'routing transfers booking' --budget 1200
```
The graph covers code relationships, not the complete conversation or PDF.
Keep accepted decisions and pending work here; verify graph results in source.


## Development references requested on 2026-12-11
- M2 implementation is committed as `a45ab546`; checkpoint is `ed2b165f`.
  Full verification: 27 pytest tests passed. Both commits were pushed.
- `../freeCodeCamp` is a shallow clone of freeCodeCamp/freeCodeCamp at
  `8d338052`: use selectively for educational examples of frontend, Python,
  databases and accessibility; do not add the entire platform as a dependency.
- `../awesome-agent-skills` is a shallow clone of heilcheng/awesome-agent-skills
  at `e683b1a`: a discovery catalog, not a preinstalled bundle. Select and inspect
  a relevant skill before installing/using it; avoid bulk installation.
- `../rtk` is the rtk-ai/rtk source checkout at `771733e`.
  Official portable RTK 1.3.0 is `../rtk-bin/rtk.exe`; its archive SHA256 was
  verified against the GitHub release digest. `rtk git status` and `rtk gain`
  were successfully run. Use it for concise command output when useful; use
  unfiltered output when diagnostics require it. No global hooks were enabled.
  Set RTK_CONFIG_DIR to the sibling `rtk-config` directory, RTK_DB_PATH to
  sibling `rtk-tracking.db`, and RTK_TELEMETRY_DISABLED=1 when invoking it.


## Sprint 2 work on 2026-12-11
- Dated Aktobe search, visible luggage/mobility controls, sorting, capacity and
  cancellation filtering, effective delayed departure bounds, midnight journeys.
- FastAPI read-only stops/routes API shares the existing routing service.
- High contrast, 44px controls, localized sorting, dated transfer cards.
- 38 tests passed including API validation, midnight/capacity cases and existing
  booking/QR/refund flows. Extended 2GIS test with malformed-response fallback.
- Native Edge demo opened on localhost:8504 with a separate sibling preview DB;
  passenger login and 850 KZT bus/train/taxi itinerary visually verified.
- NVDA started and received say-all, but full search/QR reading is unverified;
  its OneCore voice reports unsupported English. Manual multilingual acceptance
  and live 2GIS verification remain open. User explicitly chose mock/fallback
  testing because no key or verified coordinates are available.
- Changes are local, not committed or pushed. Graphify snapshot remains stale.


## Unified M2 foundation — 2026-12-11 (supersedes earlier startup notes)
- Pulled/rebased origin/main at 3429ea8f; resolved only a modify/delete conflict
  in compiled Python cache. Prior local commits rebased to 97a18671, beb91e67.
- Canonical flow: app/main.py (or root app.py) -> app/client.py HTTP ->
  app/api.py -> existing services -> SQLAlchemy/SQLite. No direct DB calls in UI.
- Removed lezdezhet_prototype, stale source dump/JSON seed, tracked pyc files,
  unused audio HTML and old DB artifacts. Old DB files preserved outside repo
  in sibling maas-legacy-m2-backup. Mobile showcase remains a separate design
  reference, not part of the supported Python runtime.
- Added bearer-session REST login/registration, own bookings/checkout/refunds,
  assigned departure edits/disruptions/QR validation, admin roles/grants/audit.
  User IDs in checkout are rejected. Services retain transactional checks.
- Corrected malformed OSRM distance parsing; accept only walking/foot step modes.
  A live public /foot request returned driving mode, now rejected to offline
  fallback. Built-in stop coordinates are approximate, not verified entrances.
- README, dependencies, Docker image and two-service Compose now match this flow.
- Final pytest: 44 passed, 1 Starlette/httpx deprecation warning, 46.80 seconds.
  Core local REST timings: 9–55 ms; not an external-network/concurrent load test.
- Live HTTP root UI login/search/checkout/QR/cancellation passed on separate DB.
  Authorization mutation was caught by REST regression; source restored.
- Docker engine unavailable here; image/Compose were reviewed, not built.
  No Windows accessibility/registry settings changed; Narrator not launched.
  Manual NVDA, mobile/contrast WCAG acceptance and surveyed walking paths remain
  unverified; automated semantics checks do not certify accessibility.
- Graphify snapshot is pre-M2 and stale; source code is authoritative.

## Sprint 2.1 — 2026-12-13
- Keep the 2GIS patterns in app/aktobe.json separate from demo RouteSegments.
  262 ordered entries, 106 distinct names. Shared names do not prove platform
  proximity. Check 15 and 22 termini with the operator before publishing.
- Test city planning through tests/test_city.py and the passenger AppTest.
  Verified timetables and stop IDs are still needed for timed connections.

## Sprint 2.2 — 2026-12-13
- app/views/city_map.py uses the local OSM snapshot for display only.
  64 representative stops plus airport landmark, 41 unmapped. Do not infer
  walking transfers or bus tracks from these points. Preserve ODbL attribution.
- Capture translated selectbox labels at render time for language switching.

## Sprint 2.3 — 2026-12-13
- Use city_points.json keyed by route/position and city_paths.json for maps.
  Rebuild paths after changing coordinates. 14 names approximate, Магазин
  Арай unresolved. The homonym on bus 42 is outside the route 8 corridor.
- Regression pair from ЖК Сункар via Сапар to Пятак (184 m) vs Аэропорт
  (coincident coordinates). Keep unknown transfer distance distinct from zero.

## Sprint 2.4 — 2026-12-13
- Use POST /api/city/journey for ranked plans. Keep GPS out of URLs and DB.
  Test browser permissions with synthetic coordinates in an isolated context.
- Test ЖК Сункар → Пятак for different priorities, and Абилкайыр Хана 10 →
  101А for Cyrillic house suffixes. Costs, timings and walking are estimates.

## Sprint 2.5 — 2026-12-13
- Daily 24kz intervals are estimates. Preserve demo warnings and explicit
  source links. City checkout uses local run timestamps and ordered indexes.
- Test idempotency, overlapping seat loads, role checks, refunds by cutoff
  and QR revocation in tests/test_timetable.py. Preview must not create rows.

## Sprint 2.6
Next.js client lives in web/ and proxies /api to FastAPI. Keep the Streamlit fallback. City times are estimates and taxi/rail are simulations. Run web/tests/browser.py with Playwright Edge and WEB_TEST_PORT set to the running Next port. It uses TestClient with temporary SQLite to avoid exhausting the four taxi seats on repeated runs. Verified 54 pytest cases, two Node tests, Next production build and Edge smoke.

## Sprint 2.7.1
On-demand taxi estimates and checkout live in app/services/taxi.py. Keep private TaxiRide segments out of public search, generic checkout and disruption replacements. Combined trips use seeded departures. Verified 55 pytest, 2 Node tests, Next build, Edge smoke with map pickup and Comfort, 375px live layout. Synthetic pricing and schematic distance only.

## Sprint 2.7.2
app/services/rail.py and web/app/RailBoard.jsx provide demo intercity departures for three future days. Reference times are snapshots, dates and fares are simulated. Preserve the suburban and combined trip paths. Verified 56 pytest cases, 2 Node tests, Next production build, Edge checkout of 206Ц coupe and live 375px layout.

## Sprint 2.7.3
connections.py plans city stop to intercity rail via bus, taxi or both. ConnectionReceipt binds retries to the original checkout. Booking validates station aliases only in combined checkout. Keep preview read-only and materialize all segments in one transaction. Verified 57 pytest cases, two Node tests, Next build and Edge mixed checkout. Demo only.

## Sprint 2.8
TripUpdates.jsx polls bookings every 15 seconds while the passenger tab is visible. Progress is timetable-based. Disruption recovery enforces intercity boarding margin and same-day same-class replacement. Verified 58 pytest cases, three Node tests, Next production build and Edge with an operator delay, alert, taxi reassignment and cancellation.

## Sprint 2.9.1 in progress
Next timetable reads city/routes and filters by number or stop. 51 is reference-only because Yandex lists Farhad to Regional Hospital while 24kz route 336 describes a loop. Verify before seeding. Four Node tests, Next build and focused Edge 375px search check passed.

## Sprint 2.9.1 — 15 lines
Route 51 now uses the explicitly labelled Bustime demo snapshot. See docs/guide.md for conflicting directories. Keep the original five pattern positions stable for booked trips. New lines use 20-minute demo headways. Verified 60 pytest tests including all 15 QR lifecycles, 4 Node tests and Edge browser smoke, plus 51 on 375 and 1360px screens.

## Nearby stops
Replaced historical Bustime 51 with supplied one-way 51 and loop 51А (16 routes total). Keep repeated labels and check coordinates by route/index, not name. Legacy trips stay linked to old tickets. Nearby search groups by platform locally. 2GIS verification pending.

## Sprint 2.9.2
Use docs/stops-to-verify.md for remaining directional gaps. The 2025 study establishes reverse endpoints only. Rebuild web/public/footpaths.json alongside city_paths.json. Edge smoke uses a simulated walk near the station.

## Sprint 2.9.3
Keep route/index keys stable. Cross-gap spans use number/start>end. Test continuity against real patterns with npm test. The graph builder also generates drive.json.gz for standalone taxi estimates. Home is an opt-in browser shortcut. Do not publish passenger pickup details in public segments.

## Sprint 2.9.4
Driver dispatch applies to new standalone taxi bookings only. Share MANAGED_ROLES from config across account management screens. The two-tab Edge test needs browser.new_context() for separate passenger and driver sessions. Check map labels at 375 px and gross earnings by Aktobe day.

## Sprint 2.9.5
Rail demo has four reference departures per day for seven simulated days. Preserve number/day when changing the margin. The station wait is computed from the actual arrival, including early last buses. Keep the demo calendar separate from provider operating dates.

## Map and theme checks
Keep bus geometry and stops in longitude/latitude order through busPaths. Convert both to Leaflet latitude/longitude only when rendering. Test the bounds on the initial route and persistence of the pink theme separately from the contrast toggle.

## Sprint 3.0.1–3.0.3
MapLibre uses local 512 CSS-pixel XYZ WebP tiles and a GeoJSON overlay. Leaflet uses the same tiles with a zoom offset of -1. Run node build-tiles.mjs in web after updating aktobe.svg. The SVG is a build input only. Test with WebGL enabled and disabled.

## Sprint 3.0.4–3.0.5
Import Traffic.jsx with its explicit extension on Windows to distinguish traffic.mjs. Demo movement uses distance along the selected route. Platform matching requires stop name and coordinates, with direction from the route index.

## Sprint 3.0.6 · 2026-12-14
Local tiles stay enabled. Optional 2GIS raster via Next /basemap uses server env only. Browser fixtures must match no-store headers for Leaflet image retries. Next build, 14 Node tests and Edge smoke with mocked MapLibre/Leaflet failover passed. Live 2GIS verification pending demo access.

## Sprint 3.0.7
City address suggestions combine the existing house index and app/places.json. Include OSM outer relation members when rebuilding places (Zhubanov University). Coordinates are [lon, lat]. Home and Work stay in localStorage per guest or account, preserving the original taxi home key.

## Sprint 3.0.8
Door walks use the selected trip's route number and platform index. The timetable and checkout must share requestFor(trip). Keep the walking limit aligned with the 4 km graph search and two 60 m endpoint links. Browser tests use simulated geolocation.

## Sprint 3.0.9
TaxiTracking is a separate create_all table for existing SQLite installations. Only the assigned active driver may send coordinates. Passenger maps for active dispatches must not play preview animations. Check stop sharing, cancellation, stale fixes and completion.

## Sprint 3.1.0
Only cache offline.html in the service worker. Run installability checks in a disposable persistent browser profile because Chromium disallows installation in incognito. Test geolocation using fake coordinates. Local production builds only register the worker on localhost or HTTPS.

## Sprint 3.1.1
Set DATABASE_URL in the backend only. Run the optional SQLite import before starting the app on an empty PostgreSQL schema. Sessions and live driver coordinates are excluded. Personal passenger favorites sync through /api/favorites, shared demo and guest places remain device-only. Local pgserver and two-profile Edge checks passed. Verify Neon separately after Render is configured.

## Sprint 3.2.5 · first PWA changes
Keep the five most recent explicitly opened bus stop pairs in tab-scoped sessionStorage per user. Exclude GPS, addresses and tickets. Only public offline.html belongs in Cache Storage. Never replay purchases on reconnect. Use LEZDEZHET_TEST_BUILD=1 for both build and start to isolate verification in web/.next-test while a demo is running.
Verified in Edge with an isolated API and persistent test profile: route restoration, clearing, offline fallback and automatic reconnect passed. The production build, 18 Node tests and full browser smoke passed.

## Sprint 3.2.5 · offline QR viewer
The service worker caches only the public offline.html viewer. Explicitly saved QR images and minimal validity metadata live in sessionStorage, separate from search history. Do not persist car keys or API responses. Operator validation remains online. Treat offline copies as unverified until passenger bookings sync.

## Sprint 3.2.6 · Rose Glass
Shared controls use CSS highlights. Only the floating mobile nav uses backdrop blur. Keep contrast mode opaque and preserve reduced-motion support. Run web/tests/themes.py against a running production WEB_URL with Playwright and Edge. Verified at 375 and 1440 px.

## Sprint 3.2.7 · map drawer
Planner controls fullscreen for journey maps. The same search form stays mounted when collapsed. Other map instances retain local fullscreen state. Edge themes.py verified button and Escape at 375 and 1440 px. Physical touch gestures remain unverified.

## Sprint 3.2.8 · departure comparison
Timetable arrival includes exit walking. journeyTiming adds only the approach to elapsed minutes. Production build, 21 Node tests and Edge browser.py with disposable database passed, including departure selection across fullscreen exit.
Journey details use an ordered timeline with scheduled stops, separate connection intervals and walking directions. Edge smoke passed with a 90 m transfer fixture and demo bookings.

## Sprint 3.2.9 · taxi booking and tracking
Use quote prices and times, driver identity and rating from the API. A/B labels keep nearby map pins distinct. Find car fits the latest valid fix and target. Production build, 21 Node tests and two-session Edge smoke passed with simulated GPS, including 320px fare selection and GPS removal.

## Sprint 3.3.0 · profile, wallet and passes
Profile and passes show a balance card while checkout keeps a compact wallet. QR enlargement uses CSS only to preserve the serialized SVG for offline use. Production build and 21 Node tests passed. Edge browser and mobile tests covered profile edits, wallet operations, QR resizing, offline parity and cancellation. Checked both wallet themes at 375px.

## Sprint 3.3.1 · role workspaces
Driver dispatch prioritizes the current job. Operator and admin desks separate actions by section. Capacity must be submitted as a number because DepartureEdit is strict. Production build, 21 Node tests and Edge browser.py passed with isolated demo data, including operator capacity persistence, admin audit and driver lifecycle at mobile widths.

## Sprint 3.3.2 · motion and mobile layout
Traffic stops its animation loop when the map leaves the viewport or the planner is covered. Motion preferences update live and manual pause persists. Wait for dialog animations to finish before measuring mobile sheets. Production build, 21 Node tests, Edge browser and mobile smoke passed on disposable data.

## Sprint 3.4.0 · demo readiness
Online and saved pass QR eligibility share expiry(). Never show a rental key as a ticket or retain refunded passes, including zero refunds. See docs/demo.md and scripts/check_demo.py. Verified 95 pytest and 21 Node tests, production build and Edge browser, themes and mobile checks. Render public route checks do not identify the deployed commit.

## Sprint 3.4.2 · admin directory
Registration counts exclude demo accounts and use Aktobe calendar days. LastLogin starts at rollout and is updated within session issuance. Booking counts include cancellations. Admin-only data stays out of public user DTOs. Verified 96 pytest, 22 Node tests, Next production build and Edge user selection at 320px.

### Sprint 3.4.3
Keep privileged fixtures in isolated tests only. Retire legacy shared access even with demo seeding disabled. Promote verified Google profiles only through a maintenance transaction and invalidate old sessions.

### Sprint 3.4.5
Mobile checks use separate Playwright contexts (iPhone 13 WebKit and Pixel 5 Chromium) with a disposable local API. The mobile suite books and cancels demo tickets, so never point it at Render. Only the handle captures pointer gestures. Movement events and vehicle simulation share one animation frame.

### Sprint 3.4.6
Recovery keys are single-use and stored as digests in EmailChallenge. Never mark an email verified solely from a recovery key. Use isolated browser tests for password changes. Public checks must not create real accounts or send messages.

### Sprint 3.4.7
Use a personal driver fixture for personal rides. Shared demo drivers must not receive personal offers. Keep QR data owner-only and mask private taxi endpoints on staff DTOs. Account cooldowns are bounded per process. Offline QR copies must respect the original session deadline. API suite 102 passed, frontend 22 passed, Next build, Edge and mobile WebKit/Chromium checks passed locally. GitHub-only release requested.

### Sprint 3.4.8
Taxi eligibility checks role, suspension, demo scope, nanny approval, shift pause and active rides. It does not track browser presence. Pausing persists across devices and allows the current trip to finish. New preferences are optional and preserve old checkout signatures. Verified 103 pytest, 22 frontend tests, production build, local Edge end-to-end and WebKit/Chromium mobile profiles. Count QR codes using .qr-display svg, since progress icons are SVGs too.

### Sprint 3.6.1
Admin → Trips uses GET /api/admin/incidents (10 rows per page, exact MAAS reference or ID). Only public bus/train legs are offered for disruption simulation. Confirmation affects the entire departure. Refunds use the existing idempotent booking cancellation service. Run web/tests/incidents.py only against an isolated seeded local server with testadmin injected as in web/tests/browser.py. The scenario modifies a shared train and checks taxi recovery, cancellation and audit. Local verification: 119 pytest, 31 frontend tests, Next build and WebKit/Chromium phone profiles.

### Sprint 3.6.2
Retry missed transfers inside the seat-release transaction after cancellation or capacity growth. Keep candidate locks ordered. Apply a complete plan only, without changing QR or settlement. Notification kind recovered and audit action connection_recovered. Focused tests cover two waiting bookings for one seat, duplicate actions, and a blocked onward taxi. Local WebKit and Chromium phone profiles verified live pass and inbox updates.

### Sprint 3.6.3
Audit with python -m scripts.audit_map. Match platforms by direction and occurrence, never by name alone. Rebuild with python scripts/build_city_paths.py .. using local osm-*.json extracts. 867 positions mapped, 29 missing, 144 estimated. See docs/stops-to-verify.md for differences and the remaining road on 46.

### Sprint 3.6.6
Smart Map uses useSheetDrag for three bus planner positions. Traffic displays simulated buses for the selected legs only. Keep the exact directional platform coordinates when opening useBoard. web/tests/rose.py checks pointer drags, bus selection and the stop board in both themes.

### Sprint 3.6.7
Smart search combines the local stop index (route order and Kazakh spelling) with POST /api/city/addresses for houses and organizations. Keep house numbers exact. Run web/tests/search.py with WEB_URL for read-only phone profile checks.

### Sprint 3.6.8
GPS shortcut opens folded mobile bus guidance. Count stop intervals across legs, keep walking separate, preserve follow on resize. WEB_URL selects target for web/tests/navigation.py. Uses synthetic fixes and emulated geolocation, no bookings.

### Sprint 3.6.9
Auto-Nanny seat and adult handoff are requests only, stored as taxi preferences and restricted to nanny rides. Car filters feed both pins and selection. web/tests/family.py signs in only on the disposable localhost:3350 build, otherwise checks guest controls.

### Sprint 3.7.0
Nanny pickup and handoff use separate owner-revealed codes. Serialize confirmation and code rotation on TaxiDispatch. Keep codes out of offline passes, links and audit details. Standard taxi boarding acknowledgement is optional. Reports are categorized audit records only, not emergency dispatch or a monitored ticket queue.
Run web/tests/safety.py and web/tests/nanny.py on disposable SQLite only. Keep OSRM_OFFLINE unset for pytest so the mocked OSRM test runs; use it for local browser demos.

### Sprint 3.7.1
Passenger support is under Passes, admin queue is the fifth staff tab. Safety reports now create tickets. Support refund and ticket decision commit together. Keep preview and confirm separate type=button controls: mobile browsers can submit reused buttons after a React render. web/tests/support.py checks pre-confirmation state with a disposable SQLite API seeded with testadmin only for the test. 130 pytest, 34 frontend and both emulated mobile profiles passed.

### Sprint 3.7.2
City bus estimates use service-day last run flags and Aktobe timestamps. Pass priority through requestFor for both timetable and purchase; comfortable adds 5 minutes per transfer. Next departure is informational only. 132 pytest and 36 frontend tests passed; timetable.py and rose.py browser checks passed on both phone profiles. No live bus telemetry.
