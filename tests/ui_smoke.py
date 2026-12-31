"""Optional development-only UI smoke test; requires Playwright and Chromium."""
import os,sys,tempfile,threading,time
from pathlib import Path
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from app import make_handler
from service import Service

with tempfile.TemporaryDirectory() as folder:
    service=Service(Path(folder)/"smoke.db")
    server=ThreadingHTTPServer(("127.0.0.1",0),make_handler(service))
    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
    url=f"http://127.0.0.1:{server.server_address[1]}"
    errors=[]
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM","/usr/bin/chromium"),args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1440,"height":1000},device_scale_factor=1)
            page.on("pageerror",lambda error:errors.append(str(error)))
            page.goto(url);page.get_by_text("Operations dashboard",exact=True).wait_for()
            page.locator("#step").click();page.wait_for_function("document.getElementById('episodeCount').textContent.includes('1 episodes')")
            page.locator("#episodes").fill("10");page.locator("#rate").select_option("20")
            page.locator("#start").click();page.wait_for_function("document.getElementById('episodeCount').textContent.includes('11 episodes')",timeout=10000)
            page.wait_for_function("document.getElementById('statusText').textContent==='Paused'")
            screenshot=Path(os.environ.get("UI_SCREENSHOT",str(Path(folder)/"dashboard.png")))
            page.screenshot(path=str(screenshot),full_page=True)
            assert page.locator("#crewList .crew").count()==6
            page.get_by_role("button",name="Learning engine",exact=True).click();page.locator("#modelRows tr").first.wait_for()
            assert page.locator("#observations").inner_text()=="11"
            page.get_by_role("button",name="Resource companion",exact=True).click();page.get_by_role("button",name="Calculate budget").click()
            page.locator("#budgetResult").wait_for();assert page.locator("#budgetWalls").inner_text()=="9"
            page.get_by_role("button",name="Simulation settings",exact=True).click()
            page.locator('input[name="crew_target"]').fill("4");page.get_by_role("button",name="Save settings").click()
            page.get_by_text("Settings saved.",exact=True).wait_for()
            page.get_by_role("button",name="History",exact=True).click();assert page.locator("#historyRows tr").count()==11
            with page.expect_download() as event:page.get_by_role("link",name="Export CSV").click()
            assert event.value.suggested_filename=="forgelab_results.csv"
            page.get_by_role("button",name="Overview",exact=True).click()
            page.set_viewport_size({"width":390,"height":844})
            page.wait_for_timeout(300)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1")
            if os.environ.get("UI_MOBILE_SCREENSHOT"):page.screenshot(path=os.environ["UI_MOBILE_SCREENSHOT"],full_page=True)
            browser.close()
        assert not errors,errors
        print("PASS: desktop UI, autonomous controls, learning tab, budget, settings, CSV download and mobile layout.")
    finally:
        server.shutdown();server.server_close();service.close()
