"""Run with Playwright and Chromium installed."""

import os, subprocess, sys
from playwright.sync_api import sync_playwright

proc = subprocess.Popen(
    [sys.executable, "app.py", "--test"], stdout=subprocess.PIPE, text=True
)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        p = b.new_page(viewport={"width": 1360, "height": 904}, reduced_motion="reduce")
        p.set_default_timeout(4000)
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(proc.stdout.readline().strip())
        p.wait_for_selector("#files button")
        p.screenshot(path="preview.png")
        p.click(".hint")
        p.click("#send")
        p.click("#pending button")
        assert "+workers: 4" in p.inner_text("#diff")
        p.screenshot(path="review.png")
        p.click("#apply")
        p.wait_for_selector("#dialog", state="hidden")
        p.get_by_text("api", exact=True).first.click()
        p.get_by_text("config.yml", exact=True).first.click()
        assert "workers: 4" in p.input_value("#editor")
        p.click("#undo")
        p.click("#apply")
        p.wait_for_selector("#dialog", state="hidden")
        p.get_by_text("config.yml", exact=True).first.click()
        assert "workers: 2" in p.input_value("#editor")
        p.click("#close")
        p.click("#home")
        p.click("#new")
        p.fill("#filename", "notes.txt")
        p.fill("#editor", "Hello")
        p.click("#propose")
        p.click("#apply")
        p.wait_for_selector("#dialog", state="hidden")
        p.get_by_text("notes.txt", exact=True).first.click()
        assert p.input_value("#editor") == "Hello"
        p.click("#close")
        p.get_by_text("plugins", exact=True).click()
        p.get_by_text("Welcome", exact=True).wait_for()
        p.click("#home")
        p.wait_for_selector("#files button")
        for width in [360, 390, 768, 1024]:
            p.set_viewport_size(dict(width=width, height=820))
            assert p.evaluate(
                "document.documentElement.scrollWidth <= innerWidth"
            ), width
        p.click("#model")
        p.select_option("#service", "Ollama")
        p.fill("#modelid", "test")
        p.check("#agree")
        p.click("#save")
        p.wait_for_selector("#dialog", state="hidden")
        assert "Ollama" in p.inner_text("#provider")
        assert not errors, errors
        b.close()
        print("UI passed")
finally:
    proc.terminate()
    proc.wait()
