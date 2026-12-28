"""Two isolated browser contexts on the disposable local demo only."""
from uuid import uuid4
import requests
from playwright.sync_api import sync_playwright, expect
from app.database import DEMO_PASSWORD

base="http://127.0.0.1:3350"
def post(path,body,token=None):
    r=requests.post(base+"/api/"+path,json=body,headers={"Authorization":"Bearer "+token} if token else {},timeout=15)
    r.raise_for_status()
    return r.json()

with sync_playwright() as pw:
    for device, engine in [("Pixel 5",pw.chromium),("iPhone 13",pw.webkit)]:
        browser=engine.launch()
        cfg=pw.devices[device].copy()
        cfg.pop("default_browser_type",None)
        errors=[]
        p,d=[post("auth/login",{"email":role+"@demo.lezdezhet.test","password":DEMO_PASSWORD})["token"] for role in ("passenger","driver")]
        def page_for(token):
            page=browser.new_page(**cfg)
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.set_default_timeout(15000)
            page.add_init_script("sessionStorage.session='"+token+"'")
            page.goto(base,wait_until="domcontentloaded")
            return page
        route=dict(start=dict(name="A",pos=[57.217321,50.2817486]),end=dict(name="B",pos=[57.17,50.29]))
        fare=post("taxi/quote",route)["fares"]["economy"]
        ride=post("taxi/bookings",dict(**route,tariff="economy",checkout_id=str(uuid4()),expected_total=fare),p)["id"]
        driver=page_for(d)
        shift=driver.locator(".shift-control button")
        expect(shift).to_have_text("Приостановить заказы",timeout=15000)
        shift.tap()
        expect(shift).to_have_text("Принимать заказы")
        shift.tap()
        expect(shift).to_have_text("Приостановить заказы")
        for dark in (False, True):
            if bool(driver.locator(".shell.dark").count()) != dark:
                driver.locator(".theme-toggle").tap()
            expect(driver.locator(".shift-status")).to_have_text("На линии")
            assert driver.evaluate("document.documentElement.scrollWidth<=innerWidth")
        job=driver.locator(".ride-offer").filter(has_text=f"№ {ride} ·")
        def action(name):
            job.get_by_role("button", name=name, exact=True).tap()
        action("Принять заказ")
        expect(job).to_have_attribute("data-active","true")
        gps = job.locator(".share-location button")
        assert gps.evaluate("el => el.offsetWidth >= el.parentElement.clientWidth * .9")
        driver.locator(".shift-links").get_by_text("Карта").tap()
        expect(driver.locator(".ride-tracking")).to_be_in_viewport()
        driver.locator(".theme-toggle").tap()
        page=page_for(p)
        page.locator('.login:not([aria-label=Войти])').wait_for()
        page.get_by_role("button",name="Мои билеты").first.tap()

        passenger=page
        def check(loc, text):
            expect(loc).to_contain_text(text,timeout=15000)
        def send(page):
            page.locator(".ride-chat form button").tap()
        passenger.locator(".chat-toggle").tap()
        passenger.locator(".chat-replies button").first.tap()
        send(passenger)
        check(driver.locator(".chat-toggle b"),"1")
        check(passenger.locator(".chat-log"),"Отправлено")
        driver.locator(".chat-toggle").tap()
        check(driver.locator(".chat-log"),"Уже выхожу")
        driver.locator(".chat-log").scroll_into_view_if_needed()
        check(passenger.locator(".chat-log"),"Прочитано")
        driver.locator(".ride-chat input").fill("Келдім · I'm here 👋")
        send(driver)
        check(passenger.locator(".chat-log"),"Келдім")
        passenger.locator(".chat-log").scroll_into_view_if_needed()
        check(driver.locator(".chat-log"),"Прочитано")
        action("Я на месте")
        action("Начать поездку")
        passenger.locator(".ride-chat input").fill("Спасибо!")
        send(passenger)
        check(driver.locator(".chat-log"),"Спасибо!")
        assert not errors,errors
        for view in (passenger,driver):
            assert view.evaluate("document.documentElement.scrollWidth<=innerWidth")
        action("Завершить поездку")
        expect(driver.locator(".shift-history")).to_contain_text(f"№ {ride} ·")
        for view in (passenger,driver):
            expect(view.locator(".chat-log")).to_have_count(0,timeout=18000)
        print(device,"quick replies, unread badge, bilingual exchange, receipts and closure OK")
        browser.close()
