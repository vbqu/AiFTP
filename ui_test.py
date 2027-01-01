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
        p.set_default_timeout(8000)
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(proc.stdout.readline().strip())
        p.wait_for_selector("#files .openFile")
        p.screenshot(path="preview.png")
        p.click("[data-sort=modified]")
        assert p.locator("#files .openFile b").first.inner_text() == "logs"
        p.click("[data-sort=name]")
        p.focus("#split")
        initial = p.locator("#assistant").bounding_box()["width"]
        p.keyboard.press("ArrowRight")
        assert p.locator("#assistant").bounding_box()["width"] == initial + 20
        p.keyboard.press("Enter")
        assert p.locator("#assistant").bounding_box()["width"] == initial
        p.click("#grid")
        p.screenshot(path="grid.png")
        assert p.get_attribute("#grid", "aria-pressed") == "true"
        p.locator("#files .openFile").first.focus()
        p.keyboard.press("ArrowRight")
        assert p.evaluate("document.activeElement.innerText") == "logs"
        p.reload()
        p.wait_for_selector("#browser.grid .openFile")
        p.click("#list")
        p.locator("#files .openFile").filter(has_text="README.md").click(button="right")
        with p.expect_download() as downloaded:
            p.locator("#fileMenu button").filter(has_text="Download").click()
        assert downloaded.value.suggested_filename == "README.md"
        assert "# Staging" in downloaded.value.path().read_text()
        p.keyboard.press("Control+k")
        p.fill("#finder","readme")
        p.press("#finder","Enter")
        assert p.input_value("#editor").startswith("# Staging")
        p.click("#close")
        data = p.evaluate_handle("""() => {
            const dt = new DataTransfer();
            dt.items.add(new File(["new document"],"draft.txt",{type:"text/plain"}));
            return dt;
        }""")
        p.dispatch_event("#files","dragover",{"dataTransfer":data})
        assert p.is_visible("#drop")
        p.dispatch_event("#files","drop",{"dataTransfer":data})
        assert p.input_value("#filename") == "draft.txt"
        assert p.input_value("#editor") == "new document"
        p.click("#close")
        assert not p.is_visible("#drop")
        assert p.locator("#files .openFile").filter(has_text="draft.txt").count() == 0
        assert p.locator("#pending button").count() == 0
        p.keyboard.press("/")
        assert p.evaluate("document.activeElement.id")== "filter"
        p.fill("#filter","json")
        assert p.locator("#files .openFile").count()==1
        p.keyboard.press("Escape")
        p.click("[data-sort=size]")
        assert p.locator("#files .openFile b").all_inner_texts()[5]=="server.properties"
        p.click("[data-sort=name]")
        p.click(".hint")
        p.click("#send")
        p.click("#pending button")
        assert "+workers: 4" in p.inner_text("#diff")
        assert "+1 added" in p.inner_text("#summary")
        p.screenshot(path="review.png")
        p.click("#apply")
        p.wait_for_selector("#dialog", state="hidden")
        p.wait_for_selector("#messages .revision")
        p.screenshot(path="undo.png")
        p.click("#messages .revision .row button")
        assert p.inner_text("#apply")=="Revert changes"
        assert "+workers: 2" in p.inner_text("#diff")
        p.screenshot(path="revert.png")
        p.click("#discard")
        p.click("#messages .revision .row button")
        p.click("#apply")
        p.click("#messages .revision .row button")
        assert p.inner_text("#apply")=="Reapply changes"
        p.click("#apply")
        p.click("#history")
        assert "api/config.yml" in p.inner_text("#form")
        p.click("#close")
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
        p.once("dialog", lambda d: d.dismiss())
        p.click("#close")
        assert p.input_value("#editor")=="Hello"
        p.press("#editor","Control+Enter")
        p.click("#apply")
        p.wait_for_selector("#dialog", state="hidden")
        p.get_by_text("notes.txt", exact=True).first.click()
        assert p.input_value("#editor") == "Hello"
        p.click("#close")
        p.get_by_text("plugins", exact=True).click()
        p.get_by_text("Welcome", exact=True).wait_for()
        p.click("#home")
        p.wait_for_selector("#files .openFile")
        p.click("#grid")
        for width in [320, 360, 390, 768, 1024]:
            p.set_viewport_size(dict(width=width, height=820))
            if width <= 760:
                p.click("#filesTab")
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            assert p.evaluate("""() => [...document.querySelectorAll('#files .file')].every(row => {
                const card = row.getBoundingClientRect();
                return card.width > 0 && [...row.children].every(child =>
                    child.getBoundingClientRect().bottom <= card.bottom + 1);
            })"""), width
        p.set_viewport_size(dict(width=390,height=844))
        p.click("#filesTab")
        p.click("#list")
        p.get_by_text("web",exact=True).first.click()
        p.get_by_text("index.html",exact=True).wait_for()
        p.get_by_role("button",name="Root",exact=True).last.click()
        p.get_by_text("compose.yaml",exact=True).wait_for()
        p.click("#assistantTab")
        assert p.inner_text("#permission") == "Ask first"
        p.click("#permission")
        p.click("#enableAuto")
        p.fill("#prompt", "Set API workers to 6")
        p.click("#send")
        p.get_by_text("Auto-applied · api/config.yml").wait_for()
        assert p.locator("#pending button").count() == 0
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        p.click("#messages .revision .row button")
        assert "-workers: 6" in p.inner_text("#diff")
        p.click("#apply")
        p.wait_for_selector("#dialog", state="hidden")
        p.click("#permission")
        assert p.inner_text("#permission") == "Ask first"
        p.click("#permission")
        p.click("#enableAuto")
        p.click("#model")
        p.set_viewport_size(dict(width=960, height=860))
        p.select_option("#service", "OpenAI")
        p.select_option("#effort","high")
        p.locator("#dialog").screenshot(path="models.png")
        p.select_option("#service", "Ollama")
        for provider, model, effort in [("OpenAI","gpt-5.4","xhigh"),("Claude","claude-sonnet-4-6","medium"),("Gemini","gemini-3.1-flash-lite","minimal"),("Ollama","qwen3:8b","off")]:
            p.select_option("#service", provider)
            p.select_option("#preset", model)
            p.select_option("#effort", effort)
            assert p.input_value("#modelid") == model
        p.select_option("#preset","")
        assert p.is_disabled("#effort")
        p.fill("#modelid", "test")
        p.select_option("#preset","gpt-oss:20b")
        p.select_option("#effort","high")
        p.check("#agree")
        p.click("#save")
        p.wait_for_selector("#dialog", state="hidden")
        assert "gpt-oss:20b · high" in p.inner_text("#provider")
        p.click("#model")
        assert p.input_value("#effort") == "high"
        assert p.input_value("#preset") == "gpt-oss:20b"
        p.click("#close")
        assert p.inner_text("#permission") == "Ask first"
        p.emulate_media(reduced_motion="no-preference")
        p.click("#grid")
        p.click("#quick")
        p.wait_for_selector("#finder")
        p.press("#finder","Escape")
        p.wait_for_selector("#dialog",state="hidden")
        assert not errors, errors
        b.close()
        print("UI passed")
finally:
    proc.terminate()
    proc.wait()
