"""Report the initial JS referenced by the production homepage, excluding lazy chunks."""
import gzip
import os
import re
from pathlib import Path

root = Path(__file__).resolve().parents[1] / (
    ".next-test" if os.getenv("LEZDEZHET_TEST_BUILD") == "1" else ".next"
)
html = (root / "server/app/index.html").read_text(encoding="utf8")
scripts = set(re.findall(r'<script\b[^>]*\bsrc="/_next/([^"?]+\.js)', html))
if not scripts:
    raise SystemExit("No scripts found. Check the build and Next.js HTML format.")
chunks = [(root / path).read_bytes() for path in scripts]
print(f"Initial JS: {len(chunks)} scripts, {sum(map(len, chunks))} bytes, "
      f"{sum(len(gzip.compress(chunk)) for chunk in chunks)} bytes gzip")
