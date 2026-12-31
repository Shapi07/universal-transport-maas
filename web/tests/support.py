"""Run on a disposable localhost demo database only."""
import os
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect
from app.database import DEMO_PASSWORD, engine



url = os.environ["WEB_URL"]
assert url == "http://127.0.0.1:3350" and engine.url.drivername == "sqlite"
assert engine.url.database.startswith("../safe-")


def login(browser, config, role):
    page = browser.new_page(**config)
    response = page.request.post(url + "/api/auth/login", data={
        "email": role + "@demo.lezdezhet.test", "password": DEMO_PASSWORD})
    assert response.ok, response.status
    token = response.json()["token"]
    page.add_init_script(f"sessionStorage.setItem('session','{token}')")
    page.set_default_timeout(18000)
    return page, {"Authorization": "Bearer " + token}


with sync_playwright() as pw:
    for engine_type, device in [(pw.webkit, "iPhone 13"), (pw.chromium, "Pixel 5")]:
        browser = engine_type.launch()
        config = pw.devices[device].copy()
        config.pop("default_browser_type", None)
        p, headers = login(browser, config, "passenger")
        a, _ = login(browser, config, "testadmin")
        errors = []
        for page in (p, a):
            page.on("pageerror", lambda err: errors.append(str(err)))
        route = dict(start=dict(name="Дом", pos=[57.217321, 50.2817486]),
                     end=dict(name="Центр", pos=[57.17, 50.29]))
        fare = p.request.post(url + "/api/taxi/quote", data=route).json()["fares"]["economy"]
        ride = p.request.post(url + "/api/taxi/bookings", headers=headers, data=dict(
            **route, tariff="economy", checkout_id=str(uuid4()), expected_total=fare))
        assert ride.ok
        p.goto(url, wait_until="domcontentloaded")
        p.locator('.login:not([aria-label=Войти])').wait_for()
        p.get_by_role("button", name="Мои билеты").first.tap()
        p.locator(".help-entry summary").tap()
        pc = p.locator(".support-center")
        ac = a.locator(".support-center")
        def button(panel, name):
            panel.get_by_role("button", name=name, exact=True).tap()
        def check(page):
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert page.locator("dialog").evaluate("e => e.scrollWidth <= e.clientWidth + 1")
        for category in ("complaint", "refund"):
            p.bring_to_front()
            button(pc, "Новое обращение")
            pc.locator("[name=category]").select_option(category)
            pc.locator("[name=booking]").select_option(str(ride.json()["id"]))
            pc.locator("textarea").fill("Test " + device)
            check(p)
            button(pc, "Отправить")
            pc.locator(".case-thread").get_by_text("Test " + device).wait_for()
            if category == "complaint":
                a.goto(url, wait_until="domcontentloaded")
                a.get_by_role("button", name="Администратор", exact=True).first.tap()
                a.locator(".desk-tabs").get_by_text("Поддержка").tap()
            else:
                a.bring_to_front()
                button(ac, "Все обращения")
                button(ac, "Обновить обращения")
            ac.locator(".case-row").first.tap()
            ac.locator("textarea").fill("Ответ " + device)
            check(a)
            if category == "complaint":
                button(ac, "Ответить и закрыть")
            else:
                ac.get_by_text("Оформить возврат", exact=False).tap()
                expect(ac.locator("form")).to_contain_text("Билет будет отменён")
                payments = p.request.get(url + "/api/bookings", headers=headers).json()
                current = next(b for b in payments if b["id"] == ride.json()["id"])
                assert current["status"] == "confirmed" and current["receipt"]["refund_cents"] is None
                button(ac, "Подтвердить возврат")
            ac.locator("form").wait_for(state="detached")
            p.bring_to_front()
            button(pc, "Обновить обращения")
            pc.get_by_text("Ответ " + device).wait_for()
            expect(pc).to_contain_text("Решено" if category == "complaint" else "Возвращено")
            button(pc, "Все обращения")
        assert not errors, errors
        print(device, "complaint, admin reply and refund OK")
        browser.close()
