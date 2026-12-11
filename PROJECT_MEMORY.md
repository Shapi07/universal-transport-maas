# LezdeZheT project memory

Updated: 2026-12-10. Source: user instructions in this chat and local checks.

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
- No GitHub push performed for this work.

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
