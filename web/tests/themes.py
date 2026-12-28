"""Check shared controls in a running web build."""
import os
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.getenv("PLAYWRIGHT_CHANNEL"))
    page = browser.new_page(reduced_motion="reduce")
    page.goto(os.getenv("WEB_URL", "http://127.0.0.1:3000"))
    toggle = page.locator(".theme-toggle")
    login = page.locator(".login")
    toggle.wait_for()
    for width in (375, 1440):
        page.set_viewport_size({"width": width, "height": 850})
        colors = set()
        for _ in range(2):
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            expect(login).to_have_css("transition-duration", "0s")
            assert "gradient" in login.evaluate("el => getComputedStyle(el).backgroundImage")
            colors.add(login.evaluate("el => getComputedStyle(el).backgroundColor"))
            if width == 375:
                nav = page.locator(".bar nav")
                assert "blur" in nav.evaluate("el => getComputedStyle(el).backdropFilter")
                contrast = page.locator(".rose-tools button[aria-label=Контраст]")
                contrast.click()
                expect(nav).to_have_css("backdrop-filter", "none")
                expect(login).to_have_css("background-image", "none")
                contrast.click()
            toggle.click()
        assert len(colors) == 2
        page.locator(".map-tab" if width == 375 else ".mapbox .expand").click()
        handle = page.locator(".map-drawer button[aria-controls=journey-search]")
        expect(handle).to_have_attribute("aria-expanded", "false")
        expect(page.locator(".planner")).to_be_hidden()
        handle.click()
        expect(page.locator(".planner")).to_be_visible()
        assert page.locator(".map-drawer").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
        page.keyboard.press("Escape")
        expect(handle).to_have_attribute("aria-expanded", "false")
        page.keyboard.press("Escape")
        expect(page.locator(".mapbox.fullscreen")).to_have_count(0)
        expect(page.locator(".planner .journey-title")).to_be_visible()
    browser.close()
