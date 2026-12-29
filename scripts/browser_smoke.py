"""Optional browser smoke test; run while backend and Vite are running.
Install playwright and Chrome/Chromium first. Set CHROMIUM_PATH if needed.
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

screens = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
screens.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    options = {"headless": True, "args": ["--no-sandbox"]}
    if os.getenv("CHROMIUM_PATH"):
        options["executable_path"] = os.environ["CHROMIUM_PATH"]
    b = p.chromium.launch(**options)
    page = b.new_page(viewport={"width":1440, "height":1000}, device_scale_factor=1)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:5173")
    page.get_by_text("M-102", exact=True).wait_for(timeout=20000)
    page.screenshot(path=str(screens/"copilot-home.png"), full_page=True)
    page.get_by_placeholder("Ask about a machine or maintenance issue...").fill("Why is M-102 overheating and what should I inspect first?")
    page.get_by_role("button", name="Ask Copilot").click()
    page.get_by_text("Possible causes", exact=True).wait_for(timeout=20000)
    page.get_by_role("button", name="M-102 Maintenance Manual").first.click()
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(350)
    page.screenshot(path=str(screens/"grounded-answer.png"), full_page=True)
    page.get_by_role("button", name="Propose ticket").click()
    page.get_by_text("Simulated ticket proposed.", exact=False).wait_for()
    page.get_by_label("Demo role").select_option("supervisor")
    page.get_by_role("button", name="Approvals", exact=True).click()
    page.get_by_role("button", name="Approve", exact=True).first.click()
    page.get_by_text("APPROVED", exact=True).last.wait_for()
    page.screenshot(path=str(screens/"approvals.png"), full_page=True)
    page.get_by_role("button", name="Operations", exact=True).click()
    page.get_by_role("button", name="Run evaluation").click()
    page.get_by_text("Mean reciprocal rank").wait_for()
    page.screenshot(path=str(screens/"evaluation.png"), full_page=True)
    assert not errors, errors
    print("BROWSER E2E PASSED: chat, citations, ticket approval, evaluation")
    b.close()
