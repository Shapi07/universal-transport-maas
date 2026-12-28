"""Production-build smoke test. Run with an isolated local demo API."""
import os
import sys
from playwright.sync_api import sync_playwright

url = os.getenv("WEB_URL", "http://127.0.0.1:3000")
with sync_playwright() as pw:
    for name in sys.argv[1:] or ["msedge"]:
        engine = pw.chromium if name in ("chrome","msedge") else getattr(pw,name)
        channel = name if name in ("chrome","msedge") else None
        errors = []
        browser = engine.launch(channel=channel, headless=True)
        device = {"webkit": "iPhone 13", "chromium": "Pixel 5"}.get(name)
        options = pw.devices[device].copy() if device else dict(
            has_touch=True, viewport={"width":375,"height":812}, is_mobile=name!="firefox")
        options.pop("default_browser_type", None)
        context = browser.new_context(**options)
        context.grant_permissions(["geolocation"])
        context.set_geolocation(dict(longitude=57.217321,latitude=50.2817486,accuracy=15))
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(25000)
        response = page.goto(url)
        assert response.headers["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert page.request.get(url + "/api/auth/me").headers["cache-control"] == "no-store"
        page.locator(".result").wait_for()
        page.locator('.map[data-ready=true]').wait_for()
        page.locator(".near-results").filter(has_text="Железнодорожный вокзал").wait_for()
        page.get_by_role("button",name="Скрыть",exact=True).click()
        assert page.locator('link[rel=manifest]').count()
        if name in ("chromium","msedge","chrome"):
            client = context.new_cdp_session(page)
            issues = client.send("Page.getInstallabilityErrors")["installabilityErrors"]
            assert not issues, issues
        for width,height in [(320,640),(375,812),(768,1024),(896,414),(1024,768),(1440,900)]:
            page.set_viewport_size(dict(width=width,height=height))
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), (name,width)
            page.locator(".install-app").tap()
            page.locator(".install-guide").wait_for()
            assert page.evaluate("document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth+1"), width
            if width <= 600:
                page.locator("dialog").evaluate("el => Promise.all(el.getAnimations().map(a => a.finished))")
                page.locator("dialog").evaluate("el => el.scrollTop = el.scrollHeight")
                assert page.locator("dialog").evaluate("""el => {
                    const box = el.getBoundingClientRect();
                    const header = el.querySelector('.sheet > .row').getBoundingClientRect();
                    return Math.abs(box.bottom - innerHeight) <= 1 && Math.abs(header.top - box.top) <= 1;
                }""")
            page.locator("dialog").get_by_role("button",name="Закрыть").tap()
        page.set_viewport_size(dict(width=390,height=844))
        page.locator(".mapbox").scroll_into_view_if_needed()
        for lang in ["1", "2", "0"]:
            page.locator(".lang select").select_option(lang)
            assert page.locator("nav").evaluate("""el => el.scrollWidth <= el.clientWidth + 1 &&
                [...el.querySelectorAll("button")].every(btn => btn.offsetWidth >= 44 &&
                btn.offsetHeight >= 44 && btn.scrollHeight <= btn.clientHeight + 1)""")
        page.locator(".install-app").tap()
        header = page.locator("[data-pullable]")
        header.evaluate("e=>Promise.all(e.closest('dialog').getAnimations().map(a=>a.finished))")
        top = header.bounding_box()["y"]
        page.mouse.move(100, top + 15)
        page.mouse.down()
        page.mouse.move(100, top + 130, steps=6)
        page.mouse.up()
        page.locator("dialog").wait_for(state="hidden", timeout=3500)
        page.locator(".map-tab").tap(timeout=4000)
        handle = page.locator(".drawer-handle")
        handle.wait_for()
        box = handle.bounding_box()
        x, y = box["x"] + box["width"]/2, box["y"] + 30
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x, y - 110, steps=6)
        page.mouse.up()
        page.locator(".map-drawer[data-snap=half]").wait_for(timeout=3000)
        handle.press("ArrowUp")
        page.locator(".map-drawer[data-snap=full]").wait_for(timeout=3000)
        handle.tap()
        assert handle.get_attribute("aria-expanded") == "false"
        page.locator(".mapbox .expand").tap()
        page.locator(".motion").tap()
        page.emulate_media(reduced_motion="reduce")
        page.emulate_media(reduced_motion="no-preference")
        page.get_by_role("button",name="Запустить движение").tap()
        page.set_viewport_size(dict(width=390,height=520))
        page.evaluate("window.scrollTo(0,document.body.scrollHeight)")
        page.wait_for_function("document.querySelector('.mapbox').getBoundingClientRect().bottom <= 0")
        marker = page.locator("[data-vehicle]").first
        page.wait_for_timeout(200)
        parked = marker.evaluate("el=>el.style.transform")
        page.wait_for_timeout(350)
        assert marker.evaluate("el=>el.style.transform") == parked
        page.set_viewport_size(dict(width=390,height=844))
        page.locator(".stop-picker").select_option("1")
        page.locator(".stop-card").wait_for()
        page.locator(".stop-card").get_by_role("button",name="Закрыть").tap()
        page.get_by_role("button",name="Показать маршрут",exact=True).first.tap()
        page.locator("dialog .primary").wait_for()
        assert not errors, errors
        page.wait_for_function("!!navigator.serviceWorker.controller")
        cached = page.evaluate("async()=> (await (await caches.open('lezdezhet-offline-v1')).keys()).map(r=>new URL(r.url).pathname)")
        assert cached == ["/offline.html"], cached
        page.locator("dialog").get_by_role("button",name="Закрыть").tap()
        start = page.get_by_label("Откуда",exact=True)
        original = start.input_value()
        page.get_by_role("button",name="Поменять местами").tap()
        assert start.input_value() != original
        page.locator(".recent-routes summary").tap()
        page.locator(".recent-routes button").first.tap()
        assert start.input_value() == original
        page.locator(".result").wait_for()
        context.set_offline(True)
        page.locator(".offline-banner").wait_for()
        page.reload(wait_until="domcontentloaded")
        page.get_by_text("Нет соединения",exact=False).wait_for()
        context.set_offline(False)
        # The fallback returns to the planner without a manual tap.
        page.locator(".result").wait_for()
        page.locator(".recent-routes summary").tap()
        page.get_by_role("button",name="Очистить историю").tap()
        page.locator(".recent-routes").wait_for(state="detached")
        # Save a real demo pass. Never send the QR payload to an external decoder.
        from app.database import DEMO_PASSWORD
        page.locator(".login").tap()
        page.locator("input[name=email]").fill("passenger@demo.lezdezhet.test")
        page.locator("input[name=password]").fill(DEMO_PASSWORD)
        page.locator("input[name=password]").press("Enter")
        page.locator("dialog").wait_for(state="hidden")
        page.locator(".result").first.tap()
        page.locator("dialog .primary").tap()
        card = page.locator(".pass").first
        qr = card.locator(".qr-display")
        if name == "webkit":
            # Check the dark pass alongside Chromium's light pass.
            page.locator("dialog").get_by_role("button", name="Закрыть").first.tap()
            page.locator(".theme-toggle").tap()
            page.locator(".shell.dark").wait_for()
            page.get_by_role("button", name="Мои билеты", exact=True).first.tap()
        assert qr.locator("svg").evaluate("el => getComputedStyle(el).backgroundColor") == "rgb(255, 255, 255)"
        qr.tap()
        assert qr.get_attribute("aria-expanded") == "true"
        assert card.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
        card.locator(".save-pass").tap()
        card.get_by_text("Удалить офлайн-копию").wait_for()
        pattern = card.locator("svg[width='182']").evaluate(
            "svg=>Array.from(svg.querySelectorAll('path'),p=>p.getAttribute('d'))")
        assert pattern and all(pattern)
        context.set_offline(True)
        page.reload(wait_until="domcontentloaded")
        image = page.locator("#passes img")
        image.wait_for()
        page.wait_for_function("document.querySelector('#passes img')?.naturalWidth>0")
        assert image.evaluate("""img=>{
          const source=decodeURIComponent(img.src.split(',')[1]);
          const svg=new DOMParser().parseFromString(source,'image/svg+xml');
          return Array.from(svg.querySelectorAll('path'),p=>p.getAttribute('d'))
        }""") == pattern
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.evaluate("""() => {
            sessionStorage.setItem("lez.deadline","1");
            document.dispatchEvent(new Event("visibilitychange"));
        }""")
        assert image.count() == 0 and not page.evaluate("sessionStorage.getItem('lez.offline.passes')")
        context.set_offline(False)
        page.locator(".result").wait_for()
        page.get_by_role("button",name="Мои билеты",exact=True).first.tap()
        # Exercise cancellation separately after the simulated offline expiry.
        card.locator(".save-pass").tap()
        card.get_by_text("Удалить офлайн-копию").wait_for()
        card.get_by_text("Отменить билет",exact=True).tap()
        card.get_by_text("Подтвердить отмену",exact=True).tap()
        page.wait_for_function("!sessionStorage.getItem('lez.offline.passes')")
        context.set_offline(True)
        page.reload(wait_until="domcontentloaded")
        page.locator("#passes").wait_for(state="attached")
        assert page.locator("#passes img").count()==0
        assert not errors,errors
        print(name, "passed", context.browser.version if context.browser else "", flush=True)
        context.close()
        browser.close()
