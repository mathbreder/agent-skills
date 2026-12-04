"""Browser acceptance checks on a freshly generated site, no remote requests."""
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

from build_marketplace_site import ROOT, build


def main():
    with tempfile.TemporaryDirectory() as tmp:
        output = Path(tmp) / "site"
        plugins = build(ROOT, output)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            for width in (390, 1280):
                page = browser.new_page(viewport={"width": width, "height": 850})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.route("http**/*", lambda route: route.abort())
                page.goto((output / "index.html").as_uri())
                expect(page.locator("#filters")).to_be_visible()
                page.keyboard.press("Tab")
                expect(page.locator(".skip")).to_be_focused()
                page.keyboard.press("Enter")
                expect(page.locator("#main")).to_be_focused()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                if plugins:
                    target = plugins[0]
                    search = page.get_by_role("searchbox")
                    search.fill(target["name"])
                    expect(page.locator("[data-plugin]:visible")).not_to_have_count(0)
                    page.locator("#category").select_option(target["group"])
                    page.locator("#client").select_option(target["clients"][0])
                    expect(page.locator("[data-plugin]:visible")).not_to_have_count(0)
                    search.fill("zzzz-no-such-plugin-999999")
                    expect(page.locator("#empty")).to_be_visible()
                    page.get_by_role("button", name="Limpar filtros").click()
                    expect(search).to_be_focused()
                    expect(page.locator("[data-plugin]:visible")).to_have_count(len(plugins))
                    page.get_by_role("link", name="Detalhes de " + target["display"], exact=True).focus()
                    page.keyboard.press("Enter")
                    expect(page.get_by_role("heading", name=target["display"], exact=True)).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.get_by_role("link", name="← Todos os plugins").click()
                    expect(page.locator("#catalog-heading")).to_be_visible()
                assert not errors, errors
                page.close()
            # Progressive enhancement: links remain usable with JS disabled.
            page = browser.new_page(java_script_enabled=False)
            page.goto((output / "index.html").as_uri())
            expect(page.locator("[data-plugin]:visible")).to_have_count(len(plugins))
            expect(page.locator("#filters")).to_be_hidden()
            browser.close()
    print("Desktop, mobile and keyboard browser checks passed")


if __name__ == "__main__":
    main()
