"""Check a generated report in Chromium. Optionally capture the README images."""

import argparse
import os
from pathlib import Path

import axe_playwright_python
from playwright.sync_api import sync_playwright


def verify(path, save):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        page = browser.new_page(viewport={"width": 1280, "height": 960})
        page.set_default_timeout(4000)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(path.resolve().as_uri())
        page.add_script_tag(
            path=str(Path(axe_playwright_python.__file__).with_name("axe.min.js"))
        )

        def check(name):
            violations = page.evaluate(
                "async()=> (await axe.run()).violations.map(x=>[x.id,x.nodes.map(n=>n.target)])"
            )
            assert not violations, (name, violations)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert not errors, errors
            print(name, "passed")

        assert page.locator(".status").inner_text().endswith("Gate failed")
        assert page.locator("[data-case]").all_text_contents() == ["S18", "S28"]
        check("Regression")
        if save:
            page.screenshot(path="docs/regression.png", full_page=True)
        page.locator('[data-case="S18"]').press("Enter")
        assert "exact calendar date" in page.locator("dialog").inner_text()
        page.locator("dialog summary").nth(1).click()
        assert "citation_ids" in page.locator("dialog").inner_text()
        check("Evidence")
        page.keyboard.press("Escape")
        page.locator("#preset").click()
        assert page.locator(".status").inner_text().endswith("Gate passed")
        check("Improvement")
        if save:
            page.screenshot(path="docs/improvement.png", full_page=True)
        page.locator("[data-kind=unchanged]").click()
        assert page.locator("[data-case]").count() == 20
        page.locator("#runs").click()
        page.locator("#sort").select_option("score")
        assert page.locator("[data-run]").first.get_attribute("data-run") == "2"
        check("History")
        page.locator("[data-run='2']").click()
        assert page.locator("[data-case]").count() == 30
        page.locator("summary").filter(has_text="Score breakdown").click()
        check("Run detail")
        page.set_viewport_size(dict(width=390, height=844))
        check("Mobile detail")
        page.locator("#compare").click()
        page.locator("#preset").click()
        check("Mobile comparison")
        page.locator("[data-case='S28']").click()
        check("Mobile evidence")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--screenshots", action="store_true")
    args = parser.parse_args()
    verify(args.file, args.screenshots)
