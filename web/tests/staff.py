"""Local disposable demo only. Add testadmin to DEMO_ACCOUNTS as in browser.py."""
import os
from playwright.sync_api import sync_playwright, expect
from app.database import DEMO_PASSWORD

with sync_playwright() as pw:
    for device, engine in [("iPhone 13", pw.webkit), ("Pixel 5", pw.chromium)]:
        browser = engine.launch()
        cfg = pw.devices[device].copy()
        cfg.pop("default_browser_type", None)
        for account in ("testadmin", "operator"):
            page = browser.new_page(**cfg)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.set_default_timeout(15000)
            page.goto("http://127.0.0.1:3350", wait_until="domcontentloaded")
            page.locator(".login").tap()
            page.locator("input[name=email]").fill(account + "@demo.lezdezhet.test")
            page.locator("input[name=password]").fill(DEMO_PASSWORD)
            page.locator("input[name=password]").press("Enter")
            desk = page.locator(".desk")
            desk.locator(".desk-tabs").wait_for()
            dialog = page.locator("dialog")
            for dark in (False, True):
                if dark:
                    desk.locator(".theme-toggle").tap()
                expect(page.locator(".shell.dark")).to_have_count(int(dark))
                expect(desk.locator(".desk-metrics b")).to_have_count(3)
                for i, selector in enumerate(
                    [".directory", "text=Заявки и льготы", "text=История действий"] if account == "testadmin"
                    else ["input[name=payload]", "input[name=capacity]", "[name=reason]"]
                ):
                    tab = desk.locator(".desk-tabs button").nth(i)
                    tab.tap()
                    expect(tab).to_have_attribute("aria-pressed", "true")
                    desk.locator(selector).first.wait_for()
                    if account == "testadmin" and i == 2:
                        if engine.name == "webkit":
                            desk.get_by_text("Записей пока нет").wait_for()
                        else:
                            desk.locator(".audit-list li").first.wait_for()
                    assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
                    if i == 0 and os.getenv("ROSE_PREVIEW"):
                        dialog.evaluate("el => el.scrollTop = 0")
                        page.wait_for_timeout(350)
                        page.screenshot(path=f"../{account}-{engine.name}-{dark}.png", scale="css")
                desk.locator(".desk-tabs button").first.tap()
            if account == "testadmin":
                desk.locator("input[type=search]").fill("operator@demo")
                desk.locator(".directory li button").first.tap()
                expect(desk.locator("select[name=role]")).to_have_value("OPERATOR")
            else:
                desk.locator(".desk-selector select").select_option(index=1)
                desk.locator(".desk-tabs button").nth(1).tap()
                desk.locator("[name=fare]").fill("175" if engine.name == "webkit" else "180")
                desk.locator("form:visible button").last.tap()
                expect(desk.locator(".departure-info")).to_contain_text("175" if engine.name == "webkit" else "180")
            desk.locator(".desk-cover button").filter(has_text="Аналитика").tap()
            page.locator(".report-stats").wait_for()
            assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
            assert not errors, errors
            print(device, account, "OK")
            page.close()
        browser.close()
