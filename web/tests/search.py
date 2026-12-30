"""Read-only mobile search smoke test against WEB_URL."""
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
        page.goto(os.environ["WEB_URL"], wait_until="domcontentloaded", timeout=60000)
        page.locator(".rose-summary").wait_for()
        field = page.get_by_label("Куда", exact=True)
        rows = page.locator(".dropdown button")
        for dark in (False, True):
            if bool(page.locator(".shell.dark").count()) != dark:
                page.locator(".theme-toggle").tap()
            for query, expected in [
                ("№51a", "4-микрорайон"),
                ("№51", "Областная больница"),
                ("анвра есет 107", "Есет Батыр"),
                ("101А Абилкайыр Хана", "101А"),
                ("ЖК Сұңқар", "ЖК Сункар"),
                ("Аэропрот", "Аэропорт"),
            ]:
                field.fill(query)
                item = rows.filter(has_text=expected).first
                item.wait_for(timeout=10000)
                if query.startswith("№"):
                    assert expected in rows.first.inner_text()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if query == "№51a":
                    assert not page.locator(".bar nav").is_visible()
                    rows.last.scroll_into_view_if_needed()
                    last = rows.last.bounding_box()
                    assert last["y"] + last["height"] <= page.viewport_size["height"] + 1
                    rows.first.scroll_into_view_if_needed()
                if os.getenv("ROSE_PREVIEW") and query == "№51a":
                    page.screenshot(path=f"../search-{engine.name}-{dark}.png", scale="css")
                item.tap(timeout=5000)
                assert expected in field.input_value(), field.input_value()
            field.fill("неттакогомагазина")
            page.locator(".dropdown").get_by_text("Ничего не найдено", exact=False).first.wait_for(timeout=5000)
            field.press("Escape")
            assert field.input_value() == "Аэропорт"
            assert page.locator(".bar nav").is_visible()
            print(device, dark, "addresses, organizations, stops and empty state OK")
        assert not errors, errors
        browser.close()
