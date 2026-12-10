# Graph Report - universal-transport-maas  (2026-12-10)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 343 nodes · 850 edges · 12 communities (9 shown, 3 thin omitted)
- Extraction: 90% EXTRACTED · 10% INFERRED · 0% AMBIGUOUS · INFERRED: 86 edges (avg confidence: 0.95)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `f1131c54`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- RouteSegment
- database.py
- config.py
- passenger_ui.py
- package.json
- schemas.py
- maas-platform
- App.js
- expo

## God Nodes (most connected - your core abstractions)
1. `RouteSegment` - 41 edges
2. `Booking` - 32 edges
3. `User` - 29 edges
4. `UserRole` - 24 edges
5. `create_passenger_booking()` - 19 edges
6. `_execute_seed()` - 18 edges
7. `render_passenger_ui()` - 18 edges
8. `BookingSettlement` - 15 edges
9. `handle_segment_delay()` - 15 edges
10. `render_admin_ui()` - 15 edges

## Surprising Connections (you probably didn't know these)
- `test_passenger_confirms_payment_then_cancels_from_my_passes()` --uses--> `Booking`  [INFERRED]
  tests/test_auth_ui.py → app/models.py
- `test_passenger_confirms_payment_then_cancels_from_my_passes()` --uses--> `BookingSettlement`  [INFERRED]
  tests/test_auth_ui.py → app/models.py
- `test_checkout_is_idempotent_and_cancellation_releases_inventory()` --uses--> `Booking`  [INFERRED]
  tests/test_booking.py → app/models.py
- `test_concurrent_checkouts_compete_for_last_seat()` --uses--> `Booking`  [INFERRED]
  tests/test_booking.py → app/models.py
- `test_booking_persists_pass_for_selected_segments()` --uses--> `Booking`  [INFERRED]
  tests/test_disruption.py → app/models.py

## Import Cycles
- None detected.

## Communities (12 total, 3 thin omitted)

### Community 0 - "RouteSegment"
Cohesion: 0.06
Nodes (27): Booking, BookingSettlement, DisruptionLog, OperatorSegmentGrant, RouteSegment, User, assigned_segments(), cancel_booking() (+19 more)

### Community 1 - "database.py"
Cohesion: 0.08
Nodes (27): UserRole, main(), _execute_seed(), get_db(), get_db_context(), init_db(), reset_db(), seed_db() (+19 more)

### Community 2 - "config.py"
Cohesion: 0.07
Nodes (15): BookingStatus, CancellationPolicy, SegmentStatus, Settings, TransportMode, _build_journey(), find_multimodal_routes(), _estimated_minutes() (+7 more)

### Community 3 - "passenger_ui.py"
Cohesion: 0.10
Nodes (17): account_access(), account_forms(), clear_account_state(), generate_qr_bytes(), generate_qr_code_image(), get_all_locations(), booking_error(), money() (+9 more)

### Community 4 - "package.json"
Cohesion: 0.09
Nodes (28): dependencies, expo@~51.0.0, @expo/metro-runtime@~3.2.3, expo-status-bar@~1.12.1, react@18.2.0, react-dom@18.2.0, react-native@0.74.1, react-native-web@~0.19.10 (+20 more)

### Community 5 - "schemas.py"
Cohesion: 0.15
Nodes (17): BookingCreateRequest, BookingDetailResponse, BookingResponse, Config, DelaySimulationRequest, DisruptionImpactItem, DisruptionLogResponse, Config (+9 more)

### Community 7 - "maas-platform"
Cohesion: 0.13
Nodes (14): interval, retries, test, timeout, build, container_name, environment, healthcheck (+6 more)

### Community 8 - "App.js"
Cohesion: 0.28
Nodes (14): AdminScreen(), App(), LanguageSwitcher(), MaaSContext, MaaSProvider(), MainAppNavigator(), PassengerPassTab(), PassengerScreen() (+6 more)

### Community 9 - "expo"
Cohesion: 0.22
Nodes (8): expo, ios, name, orientation, slug, userInterfaceStyle, version, supportsTablet

## Knowledge Gaps
- **3 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `RouteSegment` connect `RouteSegment` to `database.py`, `config.py`, `passenger_ui.py`, `.to_dict`?**
  _High betweenness centrality (0.106) - this node is a cross-community bridge._
- **Are the 19 inferred relationships involving `RouteSegment` (e.g. with `SegmentStatus` and `TransportMode`) actually correct?**
  _`RouteSegment` has 19 INFERRED edges - model-reasoned connections that need verification._
- **Should `RouteSegment` be split into smaller, more focused modules?**
  _Cohesion score 0.06442577030812324 - nodes in this community are weakly interconnected._
- **Why does `Booking` connect `RouteSegment` to `database.py`, `config.py`, `passenger_ui.py`, `.to_dict`?**
  _High betweenness centrality (0.078) - this node is a cross-community bridge._
- **Are the 12 inferred relationships involving `Booking` (e.g. with `BookingStatus` and `cancel_booking()`) actually correct?**
  _`Booking` has 12 INFERRED edges - model-reasoned connections that need verification._
- **Should `database.py` be split into smaller, more focused modules?**
  _Cohesion score 0.08240794856808883 - nodes in this community are weakly interconnected._
- **Why does `User` connect `RouteSegment` to `database.py`, `passenger_ui.py`, `.to_dict`?**
  _High betweenness centrality (0.042) - this node is a cross-community bridge._