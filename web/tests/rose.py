"""Read-only phone smoke checks for the passenger journey planner."""
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    for engine, device in [(pw.webkit, "iPhone 13"), (pw.chromium, "Pixel 5")]:
        browser = engine.launch()
        config = pw.devices[device].copy()
        config.pop("default_browser_type", None)
        page = browser.new_page(**config)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(os.environ["WEB_URL"], wait_until="domcontentloaded")
        page.locator(".rose-summary").wait_for(timeout=20000)
        for label in ("Выбрать старт", "Выбрать финиш"):
            page.get_by_role("button", name=label, exact=True).wait_for()
        for dark in (False, True):
            if page.locator(".shell.dark").count() != dark:
                page.locator(".theme-toggle").tap()
            page.wait_for_timeout(900)
            if os.getenv("ROSE_PREVIEW"):
                page.screenshot(path=f"../{engine.name}-{dark}.png", scale="css")
            print(device, dark, page.locator(".rose-summary").inner_text())
            assert page.locator(".bar nav button").count() == 4
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.locator(".map[data-ready=true]").wait_for()
            if not dark:
                panel = page.locator(".planner.compact")
                assert panel.locator(".mode-sketch:visible").count() == 3
                assert panel.locator(".points").bounding_box()["y"] < panel.locator(".modes").bounding_box()["y"]
                controls = page.locator(".traffic-controls").bounding_box()
                gps = page.locator(".mapbox .locate").bounding_box()
                assert controls["y"] + controls["height"] <= gps["y"]
            grip = page.locator(".rose-grip")
            height = page.locator(".mapbox").bounding_box()["height"]
            summary = page.locator(".rose-summary").inner_text()
            addresses = page.locator(".points input").all()
            values = [field.input_value() for field in addresses]
            grip.tap()
            assert grip.get_attribute("aria-expanded") == "false"
            assert page.locator(".mapbox").bounding_box()["height"] > height + 100
            assert page.locator(".rose-summary").inner_text() == summary
            assert all(value in grip.inner_text() for value in values)
            row = grip.locator(".mini-route").bounding_box()
            assert row["y"] + row["height"] <= page.locator(".rose-summary").bounding_box()["y"]
            assert page.locator(".rose-summary").bounding_box()["y"] + page.locator(".rose-summary").bounding_box()["height"] <= page.locator(".bar nav").bounding_box()["y"]
            if os.getenv("ROSE_PREVIEW"):
                page.wait_for_timeout(600)
                page.screenshot(path=f"../fold-{engine.name}-{dark}.png", scale="css")
            grip.tap()
            assert grip.get_attribute("aria-expanded") == "true"
            assert [field.input_value() for field in addresses] == values
            def swipe(distance, expected):
                box = grip.bounding_box()
                x, y = box["x"] + box["width"]/2, box["y"] + 15
                page.mouse.move(x, y)
                page.mouse.down()
                page.mouse.move(x, y + distance, steps=5)
                page.mouse.up()
                page.locator(f'.planner[data-sheet="{expected}"]').wait_for(timeout=3000)
            swipe(-72, 2)
            swipe(72, 1)
            swipe(72, 0)
            page.locator(".motion").tap()
            bus = page.locator('.fleet button[data-vehicle="bus"]').first
            bus.tap(timeout=4000)
            card = page.locator(".bus-card")
            card.wait_for(timeout=3000)
            assert "№ 46" in card.inner_text()
            if os.getenv("ROSE_PREVIEW"):
                page.wait_for_timeout(350)
                page.screenshot(path=f"../bus-{engine.name}-{dark}.png", scale="css")
            card.locator("li button").first.tap(timeout=4000)
            board = page.locator(".stop-card .stop-times")
            board.get_by_text("№ 46", exact=False).first.wait_for(timeout=10000)
            page.locator(".stop-card").get_by_role("button",name="Закрыть").tap()
            page.locator(".motion").tap()
            swipe(-72, 1)
            cta = page.locator(".compact > .primary")
            box = cta.bounding_box()
            assert box["y"] + box["height"] <= page.locator(".bar nav").bounding_box()["y"], box
            assert bool(page.locator(".shell.dark").count()) == dark
        cta.tap()
        page.locator("dialog .primary").wait_for()
        page.locator("dialog").get_by_role("button", name="Закрыть").first.tap()
        for index in (1, 2, 3):
            page.locator(".bar nav button").nth(index).tap()
            page.locator("dialog input").first.wait_for()
            page.locator("dialog").get_by_role("button", name="Закрыть").first.tap()
        for index in (1, 2, 0):
            tab = page.locator(".planner .modes button").nth(index)
            tab.tap()
            assert tab.get_attribute("aria-pressed") == "true"
        assert not errors, errors
        browser.close()
