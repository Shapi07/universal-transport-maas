"""Run only against a fresh local demo with the testadmin fixture."""
from datetime import datetime, timedelta
from uuid import uuid4

import requests
from playwright.sync_api import sync_playwright, expect
from app.database import DEMO_PASSWORD
from app.timeutils import AKTOBE_TZ

base = "http://127.0.0.1:3350"
api = base + "/api/"
auth = requests.post(api + "auth/login", json={
    "email": "passenger@demo.lezdezhet.test", "password": DEMO_PASSWORD
}, timeout=15).json()
headers = {"Authorization": "Bearer " + auth["token"]}
trip = requests.get(api + "routes", params={
    "origin": "Central Market", "destination": "11th Microdistrict",
    "departure_date": str(datetime.now(AKTOBE_TZ).date() + timedelta(days=1))
}, timeout=15).json()["journeys"][0]
tickets = [requests.post(api + "bookings", headers=headers, json={
    "segment_ids": trip["segment_ids"], "expected_total": trip["total_price"],
    "checkout_id": str(uuid4())
}, timeout=15).json()["booking_reference"] for _ in range(2)]

with sync_playwright() as pw:
    for i, (device, engine) in enumerate([("iPhone 13", pw.webkit), ("Pixel 5", pw.chromium)]):
        browser = engine.launch()
        cfg = pw.devices[device].copy()
        cfg.pop("default_browser_type", None)
        page = browser.new_page(**cfg)
        page.set_default_timeout(15000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base, wait_until="domcontentloaded")
        page.locator(".login").tap()
        page.locator("input[name=email]").fill("testadmin@demo.lezdezhet.test")
        page.locator("input[name=password]").fill(DEMO_PASSWORD)
        page.locator("input[name=password]").press("Enter")
        desk = page.locator(".desk")
        if i:
            desk.locator(".theme-toggle").tap()
        desk.locator(".desk-tabs button").last.tap()
        panel = desk.locator(".incidents")
        panel.locator("input[type=search]").fill(tickets[i])
        panel.get_by_text("Найти", exact=True).tap()
        card = panel.locator(".incident-case")
        expect(card).to_have_count(1)
        expect(card).to_contain_text(tickets[i])
        card.locator("summary").tap()
        card.locator("[name=segment]").select_option(index=1)
        card.locator("[name=reason]").fill("Demo test")
        if i:
            card.locator("[name=cancelled]").check()
        card.get_by_text("Проверить изменения").tap()
        expect(card.locator(".incident-confirm")).to_contain_text(f"активные брони рейса · {2-i}")
        card.get_by_text("Подтвердить", exact=True).tap()
        expect(panel.locator(".desk-feedback")).to_contain_text("0 ₸")
        expect(card).to_contain_text("Изменено")
        if not i:
            expect(panel.locator(".desk-feedback")).to_contain_text("Переносов такси · 2")
        card.locator(".refund-action").tap()
        card.get_by_text("Назад", exact=True).tap()
        card.locator(".refund-action").tap()
        card.get_by_text("Подтвердить", exact=True).tap()
        expect(card).to_contain_text(f"Возвращено · {trip['total_price']:g} ₸")
        expect(card.locator(".refund-action")).to_have_count(0)
        assert page.locator("dialog").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
        desk.locator(".desk-tabs").get_by_text("Журнал", exact=True).tap()
        desk.locator(".audit-list").get_by_text("Возврат администратором").first.wait_for()
        assert not errors, errors
        print(device, "search, simulation, refund and audit OK")
        browser.close()
