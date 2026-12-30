"""Read-only navigation smoke test. Feed synthetic fixes into the real planner."""
import os

from playwright.sync_api import sync_playwright, expect

url = os.getenv("WEB_URL", "http://127.0.0.1:3350")

with sync_playwright() as pw:
    for device, engine in [("Pixel 5", pw.chromium), ("iPhone 13", pw.webkit)]:
        browser = engine.launch()
        config = pw.devices[device].copy()
        config.pop("default_browser_type", None)
        page = browser.new_page(**config)
        page.set_default_timeout(12000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("""
        let id=0;
        Object.defineProperty(navigator,"geolocation",{value:{
          getCurrentPosition(_,bad){bad({code:1})},
          watchPosition(cb,bad){window.fix=cb; window.fail=bad; return ++id},
          clearWatch(i){if(id===i)window.fix=null}
        }});
        """)
        journeys = []
        page.on("response", lambda r: journeys.append(r) if r.url.endswith("/city/journey") and r.ok else None)
        page.goto(url,wait_until="domcontentloaded",timeout=60000)
        page.locator(".result").wait_for()
        page.locator(".trip-helper button[aria-expanded]").tap()
        page.locator(".gps-start").tap()
        page.wait_for_function("!!window.fix")
        data = page.request.get(url + "/api/city/map").json()["points"]
        legs=journeys[-1].json()["journey"]["legs"]
        def point(leg,i):
            return data[str(leg["number"])+"/"+str(leg["start_index"]+i)]["pos"]
        def send(pos,accuracy=8,age=0):
            page.evaluate("([longitude,latitude,accuracy,age])=>window.fix({coords:{longitude,latitude,accuracy},timestamp:Date.now()-age})",[*pos,accuracy,age])
        start=point(legs[0],0)
        send(start,200)
        expect(page.locator(".gps-hint")).to_contain_text("сигнала")
        send([start[0]+.002,start[1]])
        expect(page.locator(".gps-hint")).to_contain_text("Пешком")
        page.locator(".gps-layer circle").wait_for(state="attached")
        page.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'))")
        page.wait_for_function("!window.fix")
        page.evaluate("delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))")
        page.wait_for_function("!!window.fix")
        send(start)
        hint=page.locator(".gps-hint")
        expect(hint).to_contain_text("№")
        send(start,200)
        expect(hint).to_contain_text("сигнала")
        send(start)
        expect(hint).to_contain_text("№")
        n=len(legs[0]["stops"])
        send(point(legs[0],n-2))
        expect(hint).to_contain_text("Осталось остановок: 1")
        expect(page.locator(".gps-card progress")).to_have_attribute("value",str(n-2))
        expect(page.locator(".gps-card small")).to_contain_text("Пересадка на №" + str(legs[1]["number"]))
        send(point(legs[0],n-1))
        expect(hint).to_contain_text("Пересадка")
        page.locator(".gps-start").tap()
        page.wait_for_function("!window.fix")
        page.locator(".gps-start").tap()
        page.wait_for_function("!!window.fix")
        page.evaluate("window.fail({code:1})")
        expect(hint).to_contain_text("Нет доступа")
        page.locator(".helper-now:not(.gps-hint)").wait_for()
        page.locator(".gps-start").tap()
        page.locator(".gps-start").tap()
        page.wait_for_function("!!window.fix")
        off=[57.217321,50.2817486]
        old=len(journeys)
        send(off,age=14000)
        send(off,age=7000)
        assert len(journeys)==old
        with page.expect_response("**/api/city/journey") as response:
            send(off)
        assert response.value.request.post_data_json["origin"]==off
        assert response.value.json()["journey"]
        page.wait_for_function("!!window.fix")
        send(off)
        expect(page.locator(".gps-start")).to_have_attribute("aria-pressed","true")
        page.locator(".slots button").last.tap()
        page.wait_for_function("!window.fix")
        print(device,"automatic reroute and departure switch OK")
        assert not errors,errors
        print(device,"walking, GPS, exit, transfer, stop and denied OK")
        page.close()
        # Exercise the browser API too: WebKit and Chromium may differ in timestamp units.
        page = browser.new_page(**config, permissions=["geolocation"],
                                geolocation={"longitude":57.217321,"latitude":50.2817486,"accuracy":8})
        page.set_default_timeout(12000)
        if device == "Pixel 5":
            page.add_init_script("""const get=HTMLCanvasElement.prototype.getContext;
                HTMLCanvasElement.prototype.getContext=function(type,...args){
                    return type.startsWith("webgl")?null:get.call(this,type,...args)}""")
        page.goto(url,wait_until="domcontentloaded",timeout=60000)
        page.locator(".result").wait_for()
        page.locator(".theme-toggle").tap()
        page.locator(".guide-start").tap()
        expect(page.locator(".planner.compact")).to_have_attribute("data-sheet","0")
        page.context.set_geolocation({"longitude":57.2174,"latitude":50.2817486,"accuracy":8})
        page.locator(".gps-layer circle").wait_for(state="attached")
        def centered():
            page.wait_for_function("""() => {
                const dot = document.querySelector(".gps-layer circle");
                if (!dot) return false;
                const {width,height} = dot.ownerSVGElement.getBoundingClientRect();
                return Math.abs(dot.cx.baseVal.value - width/2) < 6 &&
                       Math.abs(dot.cy.baseVal.value - height/2) < 6;
            }""")
        centered()
        page.locator(".rose-grip").tap()
        expect(page.locator(".planner.compact")).to_have_attribute("data-sheet","1")
        page.wait_for_timeout(350)
        centered()
        page.locator(".rose-grip").tap()
        page.wait_for_timeout(500)
        centered()
        if os.getenv("ROSE_PREVIEW"):
            page.screenshot(path=f"../guide-{engine.name}.png",scale="css")
        button=page.locator(".gps-card button").first
        button.tap()
        expect(button).to_have_attribute("aria-pressed","false")
        button.tap()
        expect(button).to_have_attribute("aria-pressed","true")
        page.locator(".gps-card button").last.tap()
        expect(page.locator(".gps-card")).to_have_count(0)
        print(device,"browser geolocation and follow OK")
        browser.close()
