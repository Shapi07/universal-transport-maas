"""Run on a disposable localhost demo database only."""
import os
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect
from app.database import DEMO_PASSWORD, SessionLocal, engine
from app.models import NannyDriver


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
        d, driver = login(browser, config, "driver")
        uid = d.request.get(url + "/api/auth/me", headers=driver).json()["id"]
        with SessionLocal() as db:
            db.merge(NannyDriver(user_id=uid))
            db.commit()
        route = dict(start=dict(name="Дом", pos=[57.217321, 50.2817486]),
                     end=dict(name="Центр", pos=[57.17, 50.29]))
        fare = p.request.post(url + "/api/taxi/quote", data=route).json()["fares"]["economy"]
        ride = p.request.post(url + "/api/taxi/bookings", headers=headers, data=dict(
            **route, nanny=True, tariff="economy", checkout_id=str(uuid4()), expected_total=fare))
        assert ride.ok, ride.status
        d.goto(url, wait_until="domcontentloaded")
        for name in ["Принять заказ", "Я на месте"]:
            d.get_by_role("button", name=name, exact=True).tap()
        p.goto(url, wait_until="domcontentloaded")
        p.locator(".rose-summary").wait_for()
        p.get_by_role("button", name="Мои билеты").first.tap()
        for name in ["Начать поездку", "Завершить поездку"]:
            p.bring_to_front()
            p.get_by_role("button", name="Показать код").first.tap()
            code = p.locator(".nanny-code output").inner_text()
            d.bring_to_front()
            action = d.get_by_role("button", name=name, exact=True)
            expect(action).to_be_disabled()
            d.locator(".nanny-code input").fill(code)
            action.tap()
            action.wait_for(state="detached")
        p.bring_to_front()
        p.locator(".nanny-code").wait_for(state="detached")
        p.get_by_text("Сообщить о проблеме", exact=True).first.tap()
        p.get_by_role("button", name="Нужна поддержка").first.tap()
        p.get_by_text("Записано в журнал администратора").first.wait_for()
        for page in [p, d]:
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print(device, "pickup, handoff and report passed")
        browser.close()
