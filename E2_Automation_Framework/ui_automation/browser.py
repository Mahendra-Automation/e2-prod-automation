import os
from case_runtime import upload, CheckFailed
from playwright.sync_api import sync_playwright, expect

def run_steps(base_url, steps, selectors, timeout_ms=15000):
    from contextlib import closing
    if not any(s["action"] in ("text","visible","absent") for s in steps):
        raise ValueError("Add a visible console outcome")
    with sync_playwright() as api, closing(api.chromium.launch()) as browser:
        page = browser.new_page()
        page.set_default_timeout(timeout_ms)
        nav = page.goto(base_url)
        if nav is None or nav.status >= 400:
            raise CheckFailed(nav.status if nav else "NAVIGATION", "Console navigation failed")
        code, message = str(nav.status), nav.status_text
        for step in steps:
            action = step["action"]
            loc = page.locator(selectors[step["selector"]]) if "selector" in step else None
            if action == "response":
                with page.expect_response(lambda r: r.url == step["url"] and r.request.method == step["method"]) as pending:
                    loc.click()
                response = pending.value
                code, message = str(response.status), response.status_text
                if response.status != step["status"] or (step.get("message") and step["message"] not in response.text()):
                    raise CheckFailed(code, "Unexpected response to console action: " + message)
            elif action == "absent":
                expect(loc).to_have_count(0)
            elif action == "select":
                loc.select_option(step["value"])
            elif action == "click":
                loc.click()
            elif action == "fill":
                loc.fill(os.environ[step["value_env"]] if "value_env" in step else step["value"])
            elif action == "upload":
                loc.set_input_files(str(upload(step["filename"])))
            elif action == "text":
                expect(loc).to_contain_text(step["expected"])
            elif action == "visible":
                expect(loc).to_be_visible()
            elif action == "goto":
                page.goto(step["url"])
            elif action == "screenshot":
                from case_runtime import ROOT
                from pathlib import Path
                folder = ROOT/"reports/ui/screenshots"
                folder.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(folder/Path(step["name"]).name))
            else:
                raise ValueError("Unknown UI action " + action)
        return code, message
