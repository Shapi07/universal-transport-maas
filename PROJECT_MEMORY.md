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
- Existing changes are uncommitted; inspect the working tree before editing.
- Latest Python test run: 11 passed, 2026-12-10. This is not an NVDA result.
- NVDA portable was installed in the sibling `nvda-portable` directory.
- Earlier NVDA observations confirmed login announcements. Route, transfer,
  and QR-ticket end-to-end screen reader checks remain unfinished.
- Resume those checks and fix only demonstrated accessibility problems.
- Original project specification: user-provided F29JL_Group10.pdf. Consult the
  document for requirements; this memory does not replace its contents.

## Verification
From the repository in PowerShell:
```powershell
$env:PYTHONPATH=(Resolve-Path ../lez-deps).Path
$env:PYTHONDONTWRITEBYTECODE='1'
python -m pytest -q --tb=short -p no:cacheprovider tests
```

## Persistent code map
Verified on 2026-12-10: Graphify 0.9.129 built 343 nodes, 850 edges, and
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
