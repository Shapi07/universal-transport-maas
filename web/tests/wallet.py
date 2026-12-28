"""Run only against a disposable local demo with seeded accounts."""
import requests
from playwright.sync_api import sync_playwright, expect
from app.database import DEMO_PASSWORD

base = "http://127.0.0.1:3350"
with sync_playwright() as pw:
    for device, engine in [("iPhone 13", pw.webkit), ("Pixel 5", pw.chromium)]:
        browser = engine.launch()
        cfg = pw.devices[device].copy()
        cfg.pop("default_browser_type", None)
        token = requests.post(base + "/api/auth/login", json={
            "email": "passenger@demo.lezdezhet.test", "password": DEMO_PASSWORD
        }, timeout=15).json()["token"]
        page = browser.new_page(**cfg)
        page.add_init_script("sessionStorage.session='" + token + "'")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base, wait_until="domcontentloaded")
        page.locator('.login:not([aria-label=Войти])').wait_for()
        nav = page.locator(".bar nav button")
        dialog = page.locator("dialog")
        def close():
            assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
            dialog.get_by_role("button", name="Закрыть").first.tap()
            dialog.wait_for(state="hidden")
        for dark in (False, True):
            nav.nth(2).tap()
            balance = dialog.locator("[data-balance]")
            expect(dialog.locator(".wallet-body")).to_be_visible(timeout=10000)
            before = int(balance.get_attribute("data-balance"))
            dialog.locator(".wallet-add button").first.tap()
            expect(balance).to_have_attribute("data-balance", str(before + 100000))
            expect(dialog.locator("li").first).to_have_attribute("data-operation", "topup")
            close()
            nav.nth(3).tap()
            settings = dialog.locator(".profile-settings")
            settings.get_by_role("button", name="Контраст").tap()
            expect(page.locator(".shell.contrast")).to_have_count(1)
            settings.get_by_role("button", name="Контраст").tap()
            settings.locator("select").select_option("1")
            expect(dialog.locator(".profile-settings")).to_contain_text("Қазақша")
            settings.locator("select").select_option("0")
            settings.locator(".theme-toggle").tap()
            expect(page.locator(".shell.dark")).to_have_count(int(not dark))
            close()
        assert not errors, errors
        print(device, "wallet balance, top-up history, profile and preferences OK")
        browser.close()
