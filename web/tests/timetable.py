"""Check comfort transfers against the real estimated timetable."""
import os

from playwright.sync_api import sync_playwright, expect

url = os.getenv("WEB_URL", "http://127.0.0.1:3350")

with sync_playwright() as pw:
    for device, engine in [("Pixel 5", pw.chromium), ("iPhone 13", pw.webkit)]:
        browser = engine.launch()
        config = pw.devices[device].copy()
        config.pop("default_browser_type", None)
        page = browser.new_page(**config)
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.locator(".result").wait_for()
        with page.expect_response("**/city/timetable") as response:
            page.get_by_label("Приоритет", exact=True).first.select_option("comfortable")
        data = response.value
        assert data.request.post_data_json["extra_transfer_minutes"] == 5
        change = data.json()["options"][0]["transfers"][0]
        assert change["gap_minutes"] >= change["required_minutes"] >= 15
        page.locator(".result").first.tap()
        line = page.locator("dialog .journey-line")
        transfer = line.locator(".change-step").first
        expect(transfer).to_contain_text("Минимум на переход")
        expect(transfer).to_contain_text("Следующий автобус" if change["next_departure"] else "Последний рейс")
        assert line.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
        assert not errors, errors
        print(device, "comfort transfer and next service OK")
        browser.close()
