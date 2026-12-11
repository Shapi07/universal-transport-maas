# LezdeZheT project memory

Updated: 2026-12-11. Source: user instructions in this chat and local checks.

## Accepted scope
- Local transport application for Aktobe, Kazakhstan.
- Repository: https://github.com/Shapi07/universal-transport-maas
- Registration, login, roles, route search with transfers, and QR tickets.
- Walking transfer calculation with 2GIS; preserve clear fallback information.
- Kazakh, Russian, and English route speech and accessible search/ticket flows.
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
