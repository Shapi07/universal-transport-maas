"""Disposable local demo only. Never dial or send messages."""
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
        driver=page_for(d)
        driver.locator(".ride-safety summary").first.tap()
        for field,value in dict(model="Kia Rio",color="White",plate="TEST123").items():
            driver.locator(".ride-safety input[name="+field+"]").fill(value)
        driver.locator(".ride-safety button").first.tap()
        driver.get_by_text("Сохранено",exact=True).first.wait_for()
        driver.close()
        route=dict(start=dict(name="A",pos=[57.217321,50.2817486]),end=dict(name="B",pos=[57.17,50.29]))
        fare=post("taxi/quote",route)["fares"]["economy"]
        ride=post("taxi/bookings",dict(**route,tariff="economy",checkout_id=str(uuid4()),expected_total=fare),p)["id"]
        def move(state,body={}):
            post(f"driver/{ride}/{state}",body,d)
        move("accepted")
        page=page_for(p)
        page.locator('.login:not([aria-label=Войти])').wait_for()
        page.get_by_role("button",name="Мои билеты").first.tap()
        expect(page.locator(".ride-driver").first).to_contain_text("TEST123")
        card=page.locator(".ride-safety").filter(has=page.locator(".ride-sos")).first
        assert card.locator(".ride-sos").get_attribute("href")=="tel:112"
        card.get_by_text("Поделиться поездкой", exact=True).tap()
        card.locator("input[type=tel]").fill("+70000000000")
        card.get_by_text("Добавить номер").tap()
        card.get_by_text("Создать ссылку").tap()
        link=card.locator("input[readonly]").input_value()
        assert card.locator("a[href^='sms:']").count()==1
        viewer=browser.new_page(**cfg)
        viewer.on("pageerror",lambda e:errors.append(str(e)))
        viewer.goto(link)
        expect(viewer.locator("h1")).to_contain_text("Водитель")
        move("arrived")
        page.bring_to_front()
        card.get_by_role("button", name="Водитель и машина совпадают · я в салоне").tap()
        card.get_by_text("Посадка подтверждена").wait_for()
        viewer.bring_to_front()
        move("riding")
        move("location",dict(lon=57.2,lat=50.28,accuracy=9))
        viewer.locator(".driver-position").first.wait_for(timeout=20000)
        move("completed")
        viewer.get_by_role("alert").filter(has_text="GPS").wait_for(timeout=15000)
        assert not viewer.locator(".mapbox").count()
        assert not errors,errors
        print(device,"vehicle, SOS link, trusted SMS draft, shared map and completion OK")
        browser.close()
