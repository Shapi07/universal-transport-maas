"""Passenger taxi quote and review. No orders are submitted."""
import os
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    for engine, device in [(pw.webkit, "iPhone 13"), (pw.chromium, "Pixel 5")]:
        browser = engine.launch()
        cfg = pw.devices[device].copy()
        cfg.pop("default_browser_type", None)
        page = browser.new_page(**cfg)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(os.environ["WEB_URL"], wait_until="domcontentloaded")
        page.locator(".rose .modes button").nth(1).tap()
        fares = page.locator(".taxi-fares button")
        fares.first.wait_for(timeout=18000)
        for dark in (False, True):
            if bool(page.locator(".shell.dark").count()) != dark:
                page.locator(".theme-toggle").tap()
            page.wait_for_timeout(600)
            if os.getenv("ROSE_PREVIEW"):
                page.screenshot(path=f"../taxi-{engine.name}-{dark}.png", scale="css")
            cta = page.locator(".planner > .primary").bounding_box()
            assert cta["y"] + cta["height"] <= page.locator(".bar nav").bounding_box()["y"], cta
            boxes = [f.bounding_box() for f in fares.all()]
            assert len(boxes) == 2 and boxes[0]["y"] == boxes[1]["y"], boxes
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            selected = fares.nth(int(dark))
            selected.tap()
            expect(selected).to_have_attribute("aria-pressed", "true")
            expect(page.locator(".planner > .primary")).to_contain_text(selected.locator("b").inner_text())
            print(device, dark, selected.inner_text())
        page.locator(".planner > .primary").tap()
        page.locator("dialog .primary").wait_for()
        assert not errors, errors
        browser.close()
