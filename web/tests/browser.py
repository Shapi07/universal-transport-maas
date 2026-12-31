"""Optional smoke test on a disposable local demo DB. Requires Playwright Chromium."""
import os
from uuid import uuid4

from playwright.sync_api import sync_playwright


def check_basemap(browser, proxy, errors, leaflet):
    from base64 import b64decode
    page = browser.new_page()
    page.set_default_timeout(12000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    if leaflet:
        page.add_init_script("""const original = HTMLCanvasElement.prototype.getContext;
        HTMLCanvasElement.prototype.getContext = function(type,...args) {
            return type.startsWith('webgl') ? null : original.call(this,type,...args)
        }""")
    page.route("**/api/**", proxy)
    page.route("**/basemap", lambda r: r.fulfill(json={"provider":"2gis"}))
    fail = False
    def tile(route):
        if fail:
            return route.fulfill(status=503, body="")
        route.fulfill(headers={"Cache-Control":"no-store"}, content_type="image/png", body=b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="))
    page.route("**/basemap/**", tile)
    switch = page.locator(".provider-switch")
    with page.expect_response("**/basemap/**"):
        page.goto("http://127.0.0.1:" + os.getenv("WEB_TEST_PORT", "3000"))
    view = page.locator('.mapbox[data-provider="2gis"] .map[data-ready=true]')
    view.wait_for()
    assert view.get_attribute("data-engine") == ("leaflet" if leaflet else "maplibre")
    page.locator(".terminal.start").first.wait_for()
    page.evaluate("document.fonts.ready.then(() => true)")
    zoom = view.get_attribute("data-zoom")
    assert zoom is not None
    switch.click()
    page.locator("[data-provider=manual]").wait_for()
    fail = True
    with page.expect_response("**/basemap/**", timeout=4000) as response:
        switch.click()
    assert response.value.status == 503
    page.locator("[data-provider=fallback]").wait_for()
    assert page.locator(".map").get_attribute("data-zoom") == zoom
    assert page.locator(".terminal.start").first.is_visible()
    assert int(page.locator(".map").get_attribute("data-paths")) > 0
    fail = False
    with page.expect_response("**/basemap/**"):
        switch.click()
    page.wait_for_timeout(400)
    view.wait_for()
    print("basemap OK", leaflet, flush=True)
    page.close()


def check_transfer_walk(browser, proxy, client):
    # Exercise walking directions even when today's default transfer is at one platform.
    page = browser.new_page(viewport={"width": 375, "height": 812})
    page.set_default_timeout(10000)
    page.route("**/api/**", proxy)

    def with_walk(route):
        data = client.post("/api/city/journey", json=route.request.post_data_json).json()
        data["journey"]["walks"][0] = {
            "meters": 90, "minutes": 2,
            "path": [[57.21, 50.28], [57.21125, 50.28]],
        }
        route.fulfill(json=data)

    page.route("**/api/city/journey", with_walk)
    page.goto("http://127.0.0.1:" + os.getenv("WEB_TEST_PORT", "3000"))
    page.locator(".result").click()
    walk = page.locator(".change-step .foot-summary")
    assert "90 м" in walk.inner_text() and "2 мин" in walk.inner_text()
    walk.locator("summary").click()
    walk.locator("li").first.wait_for()
    page.close()


def check_kazakh_font(page):
    # Check actual rendered glyphs, not just the declared CSS family.
    page.evaluate("""async () => {
        const sample = document.createElement('span');
        sample.id = 'font-probe';
        sample.textContent = 'ӘәҒғҚқҢңӨөҰұҮүҺһІі Ақтөбе Қайда барамыз?';
        sample.style.position = 'fixed';
        document.body.append(sample);
        await document.fonts.load('600 15px "Noto Sans Variable"', sample.textContent);
    }""")
    session = page.context.new_cdp_session(page)
    session.send("DOM.enable")
    session.send("CSS.enable")
    root = session.send("DOM.getDocument")["root"]
    node = session.send("DOM.querySelector", {"nodeId": root["nodeId"], "selector": "#font-probe"})
    fonts = session.send("CSS.getPlatformFontsForNode", node)["fonts"]
    session.detach()
    page.locator("#font-probe").evaluate("el => el.remove()")
    assert fonts and all(f["isCustomFont"] and "Noto Sans" in f["familyName"] for f in fonts), fonts


def check(page, proxy):
    page.goto('http://127.0.0.1:' + os.getenv("WEB_TEST_PORT", "3000"))
    page.locator(".result").wait_for()
    check_kazakh_font(page)
    page.locator(".nearby [role=alert]").wait_for(timeout=15000)

    def click(label):
        page.get_by_role("button", name=label, exact=True).click()

    def pay(expected, taxi=False):
        page.locator(".planner > .primary").click()
        if taxi:
            page.locator('dialog .driver-check[data-status="eligible"]').wait_for()
            page.locator('dialog .ride-prefs').filter(has_text="Без музыки").wait_for()
        line = page.locator("dialog .journey-line")
        line.wait_for()
        rides = page.locator(".result .tag").count()
        assert line.locator(".ride-step").count() == rides
        assert line.locator(".change-step").count() == rides - 1
        assert line.locator(".ride-step time").count() >= 2 * rides
        page.locator("dialog .primary").click()
        page.locator(".pass .qr-display svg").nth(expected - 1).wait_for()
        qr = page.locator(".pass .qr-display").first
        svg = qr.locator("svg")
        size = svg.bounding_box()["width"]
        qr.click()
        assert svg.bounding_box()["width"] > size
        assert svg.bounding_box()["width"] == svg.bounding_box()["height"]
        qr.click()
        click("Закрыть")

    page.locator('.map[data-ready="true"]').wait_for(timeout=20000)
    assert int(page.locator(".map").get_attribute("data-paths")) > 0
    assert page.evaluate("performance.getEntriesByType('resource').some(r=>r.name.includes('/tiles/'))")
    assert not page.evaluate("performance.getEntriesByType('resource').some(r=>r.name.endsWith('/aktobe.svg'))")
    def check_motion(kind):
        marker=page.locator(f'[data-vehicle="{kind}"]').first
        # Moving markers never reach Playwright’s stable bounding box.
        page.locator(".mapbox").scroll_into_view_if_needed()
        marker.wait_for()
        page.wait_for_function("""([kind,old])=>document.querySelector('[data-vehicle="'+kind+'"]').style.transform !== old""",
                               arg=[kind,marker.evaluate("el=>el.style.transform")])
        click("Приостановить движение")
        page.wait_for_timeout(100)
        still=marker.evaluate("el=>el.style.transform")
        page.wait_for_timeout(300)
        assert marker.evaluate("el=>el.style.transform")==still
        click("Запустить движение")

    page.set_viewport_size({"width": 375, "height": 812})
    page.locator(".map-tab").click(timeout=3000)
    page.locator("main > .mapbox.fullscreen").wait_for()
    page.locator(".drawer-handle").click()
    page.locator(".map-drawer .points").wait_for()
    slots = page.locator(".slots button")
    slots.last.click()
    assert slots.last.get_attribute("aria-pressed") == "true"
    assert slots.last.locator("strong").inner_text() in page.locator(".result").inner_text()
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    page.locator("main > .mapbox:not(.fullscreen)").wait_for()
    assert slots.last.get_attribute("aria-pressed") == "true"
    page.locator(".result").click()
    line = page.locator("dialog .journey-line")
    line.locator(".change-step").first.wait_for()
    line.locator(".ride-step summary").first.click()
    line.locator(".ride-step details time").first.wait_for()
    assert line.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    click("Закрыть")
    slots.first.click()
    page.get_by_label("Куда",exact=True).fill("универ Жубанов")
    page.locator(".dropdown button").filter(has_text="Жұбанов").first.wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.get_by_label("Куда",exact=True).fill("Анвар")
    page.locator(".dropdown button").filter(has_text="Анвар").first.click()
    page.get_by_text("Работа",exact=True).click()
    page.locator(".saved-actions:visible button").filter(has_text="Сохранить · Куда").click()
    page.reload()
    page.get_by_label("Откуда",exact=True).click()
    page.locator(".dropdown button").filter(has_text="Работа · Анвар").click()
    assert "Анвар" in page.get_by_label("Откуда",exact=True).input_value()
    page.get_by_text("Работа",exact=True).click()
    page.locator(".saved-actions:visible").get_by_text("Удалить").click()
    page.get_by_label("Куда",exact=True).fill("Абилкайыр Хана 10")
    page.locator(".dropdown button").filter(has_text="Хан").first.click()
    click("Выбрать старт")
    page.locator(".map").click(position={"x":130,"y":145},force=True)
    page.wait_for_function("document.querySelector('.point input').value.includes('·')")
    page.set_viewport_size({"width": 1360, "height": 900})
    page.reload()
    page.locator('.map[data-ready="true"]').wait_for()
    check_motion("bus")
    page.emulate_media(reduced_motion="reduce")
    page.get_by_role("button", name="Запустить движение").wait_for()
    page.locator(".install-app").click()
    assert page.locator("dialog").evaluate("el=>getComputedStyle(el).animationName") == "none"
    click("Закрыть")
    page.emulate_media(reduced_motion="no-preference")
    page.get_by_role("button", name="Приостановить движение").wait_for()
    page.locator(".install-app").click()
    marker = page.locator('[data-vehicle="bus"]').first
    page.wait_for_timeout(250)
    still = marker.evaluate("el=>el.style.transform")
    page.wait_for_timeout(300)
    assert marker.evaluate("el=>el.style.transform") == still
    click("Закрыть")
    check_motion("bus")
    page.locator(".terminal.start").first.click()
    page.locator(".stop-card").filter(has_text="ЖК Сункар").wait_for()
    click("Закрыть")
    page.locator(".stop-picker").select_option("1")
    page.locator(".stop-times").filter(has_text="№ 46").wait_for()
    click("Закрыть")
    if page.locator(".map").get_attribute("data-engine") == "maplibre":
        before = float(page.locator(".map").get_attribute("data-zoom"))
        click("+")
        page.wait_for_function("z=>Number(document.querySelector('.map').dataset.zoom)>z+0.8", arg=before)
        click("Слои")
        click("Показать весь маршрут на карте")
        page.wait_for_function("z=>Math.abs(Number(document.querySelector('.map').dataset.zoom)-z)<0.1", arg=before)
    click("Тёмная тема")
    page.locator(".shell.dark").wait_for()
    page.reload()
    page.locator(".shell.dark .result").wait_for()
    assert page.locator(".shell").evaluate("el=>getComputedStyle(el).backgroundColor")=="rgb(9, 9, 11)"
    click("Контраст")
    page.locator(".shell.dark.contrast").wait_for()
    click("Контраст")
    click("Войти")
    click("Зарегистрироваться")
    page.locator("[name=name]").fill("Demo")
    email, password = f"{uuid4()}@example.test", "A1!" + str(uuid4())
    page.locator("[name=email]").fill(email)
    page.locator("[name=password]").fill(password)
    page.locator("[name=confirmation]").fill("not-the-same")
    assert not page.locator("[name=confirmation]").evaluate("el => el.validity.valid")
    page.locator("[name=confirmation]").fill(password)
    click("Создать аккаунт")
    page.locator("dialog").wait_for(state="hidden")
    picker = page.locator(".fare-picker select")
    assert picker.locator("option").count() == 1
    page.locator(".login").click()
    page.locator(".wallet [data-balance='5000000']").wait_for()
    page.locator(".profile-identity strong").wait_for()
    page.locator(".recovery summary").click()
    page.locator(".recovery input[name=password]").fill(password)
    click("Создать ключ")
    recovery = page.locator(".recovery input[readonly]").input_value()
    click("Выйти")
    page.locator("dialog").wait_for(state="hidden")
    page.locator(".login").click()
    click("Забыли пароль?")
    page.locator("[name=email]").fill(email)
    page.locator("[name=code]").fill(recovery)
    password = "Changed-" + str(uuid4())
    page.locator("[name=password]").fill(password)
    page.locator("[name=confirmation]").fill(password)
    click("Сменить пароль")
    page.locator("dialog [role=status]").filter(has_text="Пароль изменён").wait_for()
    page.locator("dialog .primary").click()
    page.locator("[name=email]").fill(email)
    page.locator("[name=password]").fill(password)
    page.locator("[name=password]").press("Enter")
    page.locator("dialog").wait_for(state="hidden")
    page.locator(".login").click()
    page.locator(".profile-edit input[name=name]").fill("Demo Rose")
    page.locator(".avatar-row button").last.click()
    page.locator(".profile-edit .primary").click()
    page.locator(".profile-identity strong").filter(has_text="Demo Rose").wait_for()
    assert page.locator(".avatar-row button").last.get_attribute("aria-pressed") == "true"
    page.locator(".wallet-card .wallet-head").click()
    page.locator(".wallet-add button").first.click()
    page.locator(".wallet [data-balance='5100000']").wait_for()
    page.locator("[data-operation=topup]").wait_for()
    page.locator(".wallet-head").click()
    page.get_by_label("Вид льготы").select_option("social")
    click("Подать заявку")
    page.get_by_text("На проверке", exact=True).wait_for()
    from app.database import DEMO_PASSWORD
    admin = page.context.browser.new_page()
    admin.set_default_timeout(12000)
    admin.route("**/api/**",proxy)
    admin.goto(page.url)
    admin.locator(".login").click()
    admin.locator("input[name=email]").fill("testadmin@demo.lezdezhet.test")
    admin.locator("input[name=password]").fill(DEMO_PASSWORD)
    admin.locator("input[name=password]").press("Enter")
    admin.locator(".desk-tabs button").nth(1).click()
    admin.locator("dialog").get_by_text("Заявки и льготы",exact=False).wait_for()
    admin.get_by_role("button",name="Одобрить на год").click()
    admin.get_by_role("button",name="Отозвать",exact=True).first.wait_for()
    admin.locator(".desk-tabs button").first.click()
    admin.set_viewport_size({"width": 320, "height": 740})
    admin.locator(".registration-stats button").nth(1).click()
    search = admin.locator(".directory input")
    search.fill(email.upper())
    admin.locator(".directory li").filter(has_text="Demo Rose").wait_for()
    assert admin.locator(".directory li").count() == 1
    assert admin.locator("dialog").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    search.fill("")
    admin.locator(".user-filters select").last.select_option("email")
    admin.locator(".user-filters select").first.select_option("DRIVER")
    admin.locator(".directory li button").filter(has_text="driver@example.test").click()
    admin.get_by_role("button",name="Выдать допуск").click()
    admin.get_by_role("button",name="Отозвать допуск").wait_for()
    admin.locator(".desk-tabs").get_by_text("Журнал", exact=True).click()
    admin.locator(".audit-list li").filter(has_text="Допуск к автоняне выдан").first.wait_for()
    admin.set_viewport_size({"width": 320, "height": 740})
    assert admin.locator("dialog").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    admin.get_by_role("button",name="Аналитика").click()
    admin.locator(".report-stats").wait_for()
    admin.get_by_role("button",name="Кабинет").click()
    admin.close()
    click("Обновить статус")
    page.get_by_text("Одобрено до",exact=False).wait_for()
    click("Закрыть")
    page.locator(".result .fare-saving").filter(has_text="−100%").wait_for()
    pay(1)
    click("Мои билеты")
    page.locator(".pass .fare-saving").filter(has_text="−100%").first.wait_for()
    click("Закрыть")
    picker.select_option("standard")
    click("Тёмная тема")
    page.locator(".shell:not(.dark)").wait_for()
    for count, mode in enumerate(["Такси", "Поезд"], 2):
        click(mode)
        page.locator(".result").filter(has_text=mode).wait_for()
        if mode == "Такси":
            check_motion("taxi")
            click("Выбрать точку подачи")
            page.locator(".map").click(position={"x": 160, "y": 200}, force=True)
            page.get_by_text("Дом",exact=True).click()
            page.locator(".saved-actions:visible button").filter(has_text="Сохранить · Откуда").click()
            other = page.context.browser.new_page()
            other.route("**/api/**", proxy)
            other.goto(page.url)
            other.get_by_role("button",name="Войти",exact=True).click()
            other.locator("[name=email]").fill(email)
            other.locator("[name=password]").fill(password)
            other.locator("[name=password]").press("Enter")
            other.locator("dialog").wait_for(state="hidden")
            other.get_by_label("Откуда",exact=True).click()
            other.locator(".dropdown button").filter(has_text="Дом · Точка подачи").wait_for()
            other.evaluate("""() => {
                sessionStorage.setItem('lez.recent.42', 'private');
                sessionStorage.setItem('lez.offline.passes', 'private');
                sessionStorage.setItem('session', 'revoked-test-session');
            }""")
            other.reload()
            other.wait_for_function("""() => !sessionStorage.session &&
                !sessionStorage.getItem('lez.recent.42') &&
                !sessionStorage.getItem('lez.offline.passes')""")
            other.close()
            page.bring_to_front()
            click("Выбрать финиш")
            page.locator(".map").click(position={"x": 350, "y": 240}, force=True)
            page.get_by_text("Дом",exact=True).click()
            page.locator(".saved-actions:visible").get_by_text("Отсюда").click()
            page.get_by_role("checkbox",name="Автоняня").check()
            page.get_by_label("Подъезд").fill("3Б")
            page.get_by_role("button",name="Без музыки",exact=True).click()
            page.get_by_label("Вход у финиша").fill("4А")
            cards = page.locator(".taxi-fares button")
            cards.first.wait_for()
            assert cards.count() == 2
            assert page.locator(".taxi-fares .vehicle").count() == 2
            assert page.locator(".taxi-estimate time").count() == 2
            assert page.locator(".taxi-fares").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
            page.set_viewport_size({"width": 320, "height": 740})
            assert page.locator(".taxi-fares").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
            cards.last.click()
            page.locator(".taxi-fares button[aria-pressed=true]").filter(has_text="Комфорт").wait_for()
            page.locator(".result b").filter(has_text=cards.last.locator("b").inner_text()).wait_for()
            page.set_viewport_size({"width": 1360, "height": 900})
        else:
            assert page.locator(".rail-days button").count() == 7
            page.locator(".rail-days button").last.click()
            page.locator(".rail-days button[aria-pressed=true]").wait_for()
            page.locator(".rail-list button").filter(has_text="Алматы-1").click()
            page.locator(".rail-list button[aria-pressed=true]").filter(has_text="Алматы-1").wait_for()
            page.locator(".rail-days button").first.click()
            page.locator(".rail-list button").filter(has_text="Астана").click()
            page.locator(".rail-classes button").last.click()
            page.locator(".result").wait_for()
            page.locator(".rail-classes button[aria-pressed=true]").filter(has_text="Купе").wait_for()
            click("С дорогой до вокзала")
            page.get_by_label("Запас на посадку").select_option("60")
            page.locator('[data-kind="taxi"]').filter(has_text="До поезда · 1 ч").wait_for()
            page.locator('[data-kind="mixed"]').click()
            page.locator('[data-kind="mixed"][aria-pressed=true]').wait_for()
            page.locator(".result .tag").nth(2).wait_for()
        pay(count, taxi=mode == "Такси")
        if mode=="Такси":
            click("Мои билеты")
            page.locator(".pass").filter(has_text="Подъезд 3Б").first.wait_for()
            click("Закрыть")
    click("Мои билеты")
    page.get_by_text("№ 206Ц · Купе · DEMO", exact=True).first.wait_for()
    click("Закрыть")
    click("С дорогой до вокзала")
    page.locator(".demo input").first.check()
    page.locator(".result .badges").filter(has_text="Такси").filter(has_text="Поезд").wait_for()
    pay(4)
    # Operator changes the published demo train while the passenger is on the planner.
    from app.database import DEMO_PASSWORD
    operator = client.post("/api/auth/login", json={
        "email":"operator@demo.lezdezhet.test", "password":DEMO_PASSWORD
    }).json()["token"]
    staff = page.context.browser.new_page(viewport={"width":375,"height":812})
    staff.route("**/api/**",proxy)
    staff.goto(page.url)
    staff.locator(".theme-toggle").click()
    staff.locator(".shell.dark").wait_for()
    staff.locator(".login").click()
    staff.locator("input[name=email]").fill("operator@demo.lezdezhet.test")
    staff.locator("input[name=password]").fill(DEMO_PASSWORD)
    staff.locator("input[name=password]").press("Enter")
    staff.locator(".desk input[name=payload]").wait_for()
    staff.locator(".desk-tabs button").nth(1).click()
    capacity = staff.locator("input[name=capacity]")
    capacity.wait_for()
    new_capacity = int(capacity.input_value()) + 1
    capacity.fill(str(new_capacity))
    staff.get_by_role("button", name="Сохранить", exact=True).click()
    staff.locator(".departure-info").filter(has_text=f"Мест · {new_capacity}").wait_for()
    assert staff.locator("dialog").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    staff.locator(".desk-tabs button").last.click()
    staff.locator("input[name=reason]").wait_for()
    staff.locator(".desk-tabs button").first.click()
    staff.get_by_role("button",name="Аналитика").click()
    staff.locator(".route-bar").first.wait_for()
    staff.get_by_role("button",name="30 дн.").click()
    staff.locator(".daily-chart span").nth(29).wait_for()
    staff.get_by_role("button",name="Выручка",exact=True).click()
    staff.get_by_text("Данные по дням").click()
    assert staff.locator(".analytics tbody tr").count() == 30
    assert staff.evaluate("document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth+1")
    staff.close()
    train = next(s for s in client.get("/api/segments").json()
                 if s["transport_type"].upper()=="TRAIN" and s["route_name"].startswith("Demo "))
    changed = client.post(f"/api/segments/{train['id']}/disruption",
                          headers={"Authorization":"Bearer "+operator},
                          json={"delay_minutes":25})
    assert changed.json()["rescheduled_taxis_count"] >= 1
    page.locator(".trip-alert").click(timeout=23000)
    page.locator(".trip-steps").get_by_text("Перенесено",exact=True).first.wait_for()
    page.locator(".journey-state").filter(has_text="0 ₸").first.wait_for()
    page.locator(".trip-steps del").first.wait_for()
    page.locator(".pass .qr-display svg").nth(3).wait_for()
    page.get_by_text("Отменить билет", exact=True).first.click()
    page.get_by_role("button", name="Подтвердить отмену").first.click()
    page.get_by_text("Отменён", exact=True).wait_for()
    assert page.locator(".pass .qr-display svg").count() == 3
    click("Закрыть")
    click("Расписание")
    search=page.get_by_role("searchbox")
    search.fill("51")
    page.locator(".route-reference").wait_for()
    assert "Кызылжарская средняя школа" in page.locator(".route-reference").inner_text()
    assert page.locator(".arrival").count()==55
    assert "Бронирование недоступно" in page.locator(".route-reference").inner_text()
    search.fill("51a")
    page.locator(".route-reference").filter(has_text="4-микрорайон").wait_for()
    assert page.locator(".arrival").count()==84
    search.fill("Сункар")
    click("№ 46")
    page.locator(".arrival").first.wait_for()
    click("Закрыть")
    click("Автобус")
    page.set_viewport_size({"width": 375, "height": 812})
    page.locator(".slots button").first.wait_for()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.context.grant_permissions(["geolocation"])
    page.context.set_geolocation({"longitude":57.217321,"latitude":50.2817486})
    page.reload()
    page.locator(".near-results").filter(has_text="Железнодорожный вокзал").wait_for()
    assert page.locator(".near-line:visible").count() >= 2
    page.locator(".near-line:visible").filter(has_text="№ 51").filter(has_text="Акация").first.wait_for()
    page.locator(".foot-summary").filter(has_text="Вы у остановки").wait_for()
    page.context.set_geolocation({"longitude":57.2165,"latitude":50.28175,"accuracy":125})
    click("Остановки рядом")
    page.locator(".foot-summary").filter(has_text="Пешком").wait_for()
    page.locator('.map[data-dashed="true"]').wait_for()
    page.locator(".gps-accuracy").filter(has_text="125").wait_for()
    page.locator(".near-results .walk-steps summary").first.click()
    page.locator(".near-results .walk-steps li").first.wait_for()
    click("Маршрут от меня")
    assert page.get_by_label("Откуда",exact=True).input_value()=="Моё местоположение"
    page.locator(".result").wait_for()
    click("Показать маршрут")
    page.locator("dialog .foot-summary").first.wait_for()
    click("Закрыть")
    click("Остановки рядом")
    page.locator(".near-results").wait_for()
    page.get_by_role("button",name="Отсюда").first.click()
    assert page.get_by_label("Откуда",exact=True).input_value()=="Железнодорожный вокзал"
    page.locator(".lang select").select_option("1")
    page.get_by_text("Қайда барамыз?").wait_for()
    page.locator(".lang select").select_option("2")
    page.get_by_text("Where to?").wait_for()


if __name__ == "__main__":
    import tempfile
    import sys
    from pathlib import Path
    from fastapi.testclient import TestClient

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["DATABASE_URL"] = "sqlite:///" + (Path(tmp) / "test.db").as_posix()
        from app.api import app
        from app.database import engine, DEMO_ACCOUNTS
        assert engine.dialect.name == "sqlite"
        DEMO_ACCOUNTS["testadmin"] = ("Test Admin", "ADMIN")
        from urllib.parse import urlsplit

        with TestClient(app) as client, sync_playwright() as pw:
            from sqlalchemy.orm import Session
            from app.services.auth import _create_account
            from app.config import UserRole
            from app.database import DEMO_PASSWORD
            with Session(engine) as db:
                _create_account(db, "Personal Driver", "driver@example.test", DEMO_PASSWORD, UserRole.DRIVER)

            def proxy(route):
                r = route.request
                url = urlsplit(r.url)
                response = client.request(
                    r.method, url.path + ("?" + url.query if url.query else ""),
                    headers={k: v for k, v in r.headers.items()
                             if k in ("authorization", "content-type")},
                    content=r.post_data_buffer,
                )
                route.fulfill(status=response.status_code, body=response.content,
                              content_type="application/json")

            browser = pw.chromium.launch(channel=os.getenv("PLAYWRIGHT_CHANNEL"), headless=True)
            page = browser.new_context().new_page()
            page.set_default_timeout(8000)
            page.route("**/api/**", proxy)
            try:
                errors=[]
                page.on("pageerror",lambda e: errors.append(str(e)))
                for leaflet in (False, True):
                    check_basemap(browser, proxy, errors, leaflet)
                check_transfer_walk(browser, proxy, client)
                check(page, proxy)
                assert not errors, errors
                from app.database import DEMO_PASSWORD
                driver = page.context.new_page()
                driver.route("**/api/**",proxy)
                driver.set_default_timeout(12000)
                driver.goto(page.url)
                driver.get_by_role("button",name="Sign in",exact=True).click()
                driver.locator("input[name=email]").fill("driver@example.test")
                driver.locator("input[name=password]").fill(DEMO_PASSWORD)
                driver.locator("input[name=password]").press("Enter")
                driver.get_by_text("My shift").wait_for()
                driver.set_viewport_size({"width":375,"height":812})
                driver.locator(".shift-summary").wait_for()
                assert driver.evaluate("document.documentElement.scrollWidth <= innerWidth")
                driver.locator(".inbox-bell b").wait_for()
                driver.locator(".inbox-bell").click()
                driver.locator(".notice-item[data-kind=offer]").first.wait_for()
                assert driver.evaluate("document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth")
                driver.locator(".notice-item[data-kind=offer]").first.click()
                driver.locator(".job").filter(has_text="Child ride").first.wait_for()
                driver.locator(".ride-prefs").filter(has_text="No music").wait_for()
                driver.get_by_role("button",name="Pause offers").click()
                driver.get_by_role("button",name="Resume offers").wait_for()
                assert not driver.locator(".ride-offer").count()
                driver.get_by_role("button",name="Resume offers").click()
                driver.get_by_role("button",name="Accept ride").click()
                driver.locator('.ride-progress [aria-current="step"]').filter(has_text="Pickup").wait_for()
                driver.get_by_text("Entrance 3Б",exact=False).wait_for()
                driver.locator(".driver .map").wait_for()
                assert driver.evaluate("document.documentElement.scrollWidth<=innerWidth")
                driver.locator(".driver .terminal").first.wait_for()
                assert driver.locator(".driver .terminal").first.bounding_box()["height"] < 70
                driver.get_by_text("Door 4А",exact=False).wait_for()
                driver.get_by_role("button",name="Share location",exact=True).click()
                driver.get_by_text("GPS shared",exact=True).wait_for()
                driver.locator(".driver-position").wait_for()
                eta = driver.locator(".ride-eta").filter(has_text="Pickup in")
                eta.wait_for()
                initial = eta.inner_text()
                page.bring_to_front()
                page.locator(".inbox-bell").click()
                page.locator(".notice-item[data-kind=accepted]").wait_for(timeout=15000)
                page.get_by_role("button",name="Mark visible as read").click()
                page.locator(".inbox-bell b").wait_for(state="detached",timeout=15000)
                page.get_by_role("button",name="Close",exact=True).click()
                page.get_by_role("button", name="My passes",exact=True).first.click()
                marker = page.locator(".ride-tracking .driver-position")
                marker.wait_for(timeout=18000)
                assert page.locator(".ride-driver strong").inner_text().strip()
                page.locator(".ride-driver .driver-score").wait_for()
                page.locator(".ride-tracking .focus-car").click()
                passenger_eta = page.locator(".ride-tracking .ride-eta")
                passenger_eta.wait_for()
                assert page.locator(".ride-stops li").count() == 2
                assert page.locator(".ride-tracking .terminal.start").inner_text() == "A"
                assert page.locator(".ride-tracking .terminal.end").inner_text() == "B"
                assert passenger_eta.inner_text() == initial
                driver.bring_to_front()
                page.context.set_geolocation({"longitude":57.18,"latitude":50.28,"accuracy":8})
                driver.locator(".ride-tracking small").filter(has_text="±8 m").wait_for(timeout=20000)
                moved = eta.inner_text()
                assert moved != initial
                page.bring_to_front()
                page.locator(".ride-tracking small").filter(has_text="±8 m").wait_for(timeout=20000)
                assert passenger_eta.inner_text() == moved
                assert page.locator(".ride-tracking [data-vehicle]").count()==0
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                driver.bring_to_front()
                driver.get_by_role("button",name="Stop sharing").click()
                page.bring_to_front()
                marker.wait_for(state="detached",timeout=18000)
                assert passenger_eta.count() == 0
                page.locator(".ride-tracking").get_by_text("No recent driver position").wait_for()
                driver.bring_to_front()
                assert page.locator(".ride-tracking .focus-car").count() == 0
                for text in ["I've arrived","Start ride","Finish ride"]:
                    if text != "I've arrived":
                        page.bring_to_front()
                        page.get_by_role("button", name="Show code").first.click(timeout=18000)
                        code = page.locator(".nanny-code output").first.inner_text()
                        driver.bring_to_front()
                        driver.locator(".nanny-code input").fill(code)
                    driver.get_by_role("button",name=text,exact=True).click()
                driver.get_by_text("Completed · 1").wait_for()
                page.set_viewport_size({"width":375,"height":812})
                page.bring_to_front()
                page.locator(".ride-tracking").wait_for(state="detached",timeout=18000)
                page.locator(".taxi-state").filter(has_text="Ride completed").first.wait_for(timeout=18000)
                page.locator('.ride-progress [aria-current="step"]').filter(has_text="Finish").first.wait_for()
                form = page.locator("form.ride-review").first
                form.get_by_role("button",name="5 out of 5").click()
                form.locator("textarea").fill("Thanks for the ride!")
                assert page.evaluate("document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth")
                form.get_by_role("button",name="Submit rating").click()
                page.locator("section.ride-review").filter(has_text="Thanks for the ride!").wait_for()
                driver.bring_to_front()
                driver.locator(".driver-reviews .driver-score").filter(has_text="5.0 / 5").wait_for(timeout=18000)
                driver.get_by_text("Recent reviews",exact=True).click()
                driver.get_by_text("Thanks for the ride!",exact=True).wait_for()
                driver.close()
                page.set_viewport_size({"width":1360,"height":900})
                page.bring_to_front()
                page.get_by_role("button",name="Close",exact=True).click()
                page.locator(".inbox-bell").click()
                page.locator(".notice-item[data-kind=completed]").wait_for(timeout=15000)
                assert page.locator(".notice-item[data-kind=accepted].unread").count() == 0
                page.get_by_role("button",name="Close",exact=True).click()
                page.context.set_geolocation({"longitude":57.2165,"latitude":50.28175,"accuracy":8})
                page.get_by_role("button",name="Car sharing",exact=True).click()
                page.locator(".car-pin").nth(14).wait_for()
                page.locator('[data-car="AK-02"]').click()
                page.locator(".car-choice").filter(has_text="Kia Rio").wait_for()
                page.set_viewport_size({"width":375,"height":812})
                page.get_by_role("button",name="Nearest car").click()
                page.locator(".car-walk").filter(has_text="79 m").wait_for()
                page.locator('.map[data-dashed="true"]').wait_for()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                page.locator(".car-choice").get_by_role("button",name="Rent · 1200 ₸").click()
                page.locator(".car-key [role=timer]").wait_for()
                rental = page.locator(".pass").filter(has=page.locator(".car-key"))
                assert rental.locator(".qr-display, code").count() == 0
                page.locator(".wallet-head").click()
                page.locator("[data-operation=payment]").first.wait_for()
                page.locator("[data-operation=refund]").first.wait_for()
                assert page.evaluate("document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth+1")
                page.locator(".wallet-head").click()
                for label in ("Unlock car","Lock car","End rental"):
                    page.locator(".car-key").get_by_role("button",name=label,exact=True).click()
                page.locator(".car-key").get_by_text("Rental complete").wait_for()
                assert page.evaluate("document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth")
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            except Exception:
                print(errors, page.locator(".results").all_inner_texts()[:1])
                raise
            finally:
                browser.close()
                engine.dispose()
            print("Browser smoke passed")
