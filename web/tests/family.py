"""Sprint 3.6.9 mobile checks. Only sign in on disposable local builds."""
import os
from playwright.sync_api import sync_playwright

url = os.environ["WEB_URL"]
local = url == "http://127.0.0.1:3350"
with sync_playwright() as pw:
    for engine, device in [(pw.webkit, "iPhone 13"), (pw.chromium, "Pixel 5")]:
        browser = engine.launch()
        config = pw.devices[device].copy()
        config.pop("default_browser_type", None)
        page = browser.new_page(**config)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        if local:
            from app.database import DEMO_PASSWORD
            auth = page.request.post(url + "/api/auth/login", data={
                "email": "passenger@demo.lezdezhet.test", "password": DEMO_PASSWORD})
            assert auth.ok, auth.status
            page.add_init_script(f"sessionStorage.setItem('session', '{auth.json()['token']}')")
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        page.locator(".rose-summary").wait_for()
        page.set_default_timeout(7000)
        page.locator(".modes button").nth(1).tap()
        nanny = page.locator("label").filter(has_text="Автоняня").locator("input")
        nanny.tap()
        for label in ("Детское кресло", "Передать взрослому"):
            option = page.get_by_role("button", name=label)
            option.tap()
            assert option.get_attribute("aria-pressed") == "true"
        nanny.tap()
        assert option.count() == 0
        nanny.tap()
        assert option.get_attribute("aria-pressed") == "false"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("button", name="Каршеринг", exact=True).first.tap()
        if local:
            page.locator(".car-choice").wait_for()
            page.locator(".theme-toggle").tap()
            for button in page.locator(".car-filters button").all():
                button.tap()
                assert button.get_attribute("aria-pressed") == "true"
            prices = page.locator(".car-list button").all_inner_texts()
            values = [int(item.split(" ₸")[0].split()[-1]) for item in prices]
            assert values and values == sorted(values)
            assert str(values[0]) + " ₸" in page.locator(".car-choice").inner_text()
            assert len(values) == page.locator(".car-pin").count()
        else:
            page.get_by_text("Войти для выбора авто").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        print(device, "family & cars OK")
        browser.close()
