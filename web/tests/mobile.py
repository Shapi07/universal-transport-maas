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
        context = engine.launch_persistent_context("", channel=channel, headless=True,
            has_touch=True, viewport={"width":375,"height":812},is_mobile=name!="firefox")
        context.grant_permissions(["geolocation"])
        context.set_geolocation(dict(longitude=57.217321,latitude=50.2817486,accuracy=15))
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(25000)
        page.goto(url)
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
            page.locator("dialog").get_by_role("button",name="Закрыть").tap()
        page.set_viewport_size(dict(width=390,height=844))
        page.locator(".stop-picker").select_option("1")
        page.locator(".stop-card").wait_for()
        page.locator(".stop-card").get_by_role("button",name="Закрыть").tap()
        page.get_by_role("button",name="Найти маршрут",exact=True).first.tap()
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
        print(name, "passed", context.browser.version if context.browser else "", flush=True)
        context.close()
