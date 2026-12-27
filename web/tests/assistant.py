"""Mobile smoke check against a disposable local production build."""
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    for device, engine in [("Pixel 5", pw.chromium), ("iPhone 13", pw.webkit)]:
        browser = engine.launch()
        config = pw.devices[device].copy()
        config.pop("default_browser_type", None)
        page = browser.new_page(**config, permissions=["geolocation"],
                                geolocation={"longitude":57.217321,"latitude":50.2817486})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(15000)
        schedules = []
        page.on("response", lambda r: schedules.append(r) if r.url.endswith("/city/timetable") and r.ok else None)
        page.goto("http://127.0.0.1:3350", wait_until="domcontentloaded")
        page.locator(".result").wait_for()
        page.locator(".near-results .trip-helper .row").first.wait_for()
        print(device, "nearest board OK")
        toggle = page.locator(".trip-helper button[aria-expanded]")
        toggle.tap()
        page.locator(".helper-cost strong").wait_for()
        page.locator(".trip-helper li").first.wait_for()
        page.locator(".trip-helper button:has(+ ol)").tap()
        page.locator(".helper-now").wait_for()
        ride = schedules[-1].json()["options"][0]
        def advance(stamp, minutes, index):
            instant = datetime.fromisoformat(stamp + "+05:00") + timedelta(minutes=minutes)
            page.clock.set_fixed_time(instant)
            page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            expect(page.locator(".trip-helper li").nth(index)).to_have_attribute("aria-current", "step")
        first = ride["legs"][0]["times"]
        advance(first[0], -2, 0)
        advance(first[0], 0, 1)
        if len(ride["legs"]) > 1:
            advance(first[-1], 0, 3)
        advance(ride["arrival"], 0, -1)
        print(device, "timed guidance OK", len(ride["legs"]), "legs")
        toggle.tap()
        page.locator(".helper-mini .helper-now").wait_for()
        page.locator(".slots button").last.tap()
        page.locator(".helper-now").wait_for(state="detached")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors, errors
        print(device,"comparison, guidance and departure switch OK")
        browser.close()
