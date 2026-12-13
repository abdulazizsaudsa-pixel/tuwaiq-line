import sys, os, json, re
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8765"; OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    def ctx(w, h, mobile=False):
        c = b.new_context(viewport=dict(width=w, height=h), device_scale_factor=1, accept_downloads=True, locale="en-US")
        pg = c.new_page()
        pg.on("console", lambda m: errs.append(f"[{m.type}] {m.text}") if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
        return c, pg
    c, pg = ctx(1440, 900)
    pg.goto(BASE + "/#/"); pg.wait_for_selector(".hero"); pg.wait_for_timeout(5200); pg.screenshot(path=f"{OUT}/home_en.png")
    pg.screenshot(path=f"{OUT}/home_en_full.png", full_page=True)
    pg.click("#langseg [data-l=ar]"); pg.wait_for_timeout(5500); pg.screenshot(path=f"{OUT}/home_ar.png")
    pg.click("#langseg [data-l=en]")
    pg.goto(BASE + "/#/studio"); pg.wait_for_selector("#prompt")
    pg.click("[data-ex=construction]"); pg.wait_for_timeout(300); pg.screenshot(path=f"{OUT}/studio_en.png")
    pg.click("#gen"); pg.wait_for_selector(".build"); pg.wait_for_timeout(250); pg.screenshot(path=f"{OUT}/build.png")
    pg.wait_for_selector(".res-h", timeout=60000); pg.wait_for_timeout(1500); pg.screenshot(path=f"{OUT}/result_dash.png")
    print("URL", pg.url)
    with pg.expect_download() as d: pg.click("#dl")
    d.value.save_as(f"{OUT}/dl.xlsx"); print("DOWNLOAD", d.value.suggested_filename)
    pg.click(".tab[data-i='1']"); pg.wait_for_timeout(500); pg.screenshot(path=f"{OUT}/result_sheet.png")
    pg.click("#svb"); pg.wait_for_timeout(600)
    pg.click("#edb"); pg.wait_for_selector(".eg"); pg.wait_for_timeout(300); pg.screenshot(path=f"{OUT}/edit.png")
    pg.fill(".eg tbody tr:first-child td:nth-child(2) input", "Edited by test"); 
    pg.click("#ap"); pg.wait_for_selector(".res-h", timeout=60000); pg.wait_for_timeout(800)
    pg.click(".tab[data-i='1']"); pg.wait_for_timeout(300)
    print("EDITED", "Edited by test" in pg.inner_text(".sheet"))
    pg.goto(BASE + "/#/templates"); pg.wait_for_selector(".tpl"); pg.wait_for_timeout(9000); pg.screenshot(path=f"{OUT}/templates.png")
    pg.click(".tpl[data-id=wedding]"); pg.wait_for_selector("#tpwb", timeout=30000); pg.wait_for_timeout(1200); pg.screenshot(path=f"{OUT}/tpl_modal.png"); pg.keyboard.press("Escape")
    pg.goto(BASE + "/#/projects"); pg.wait_for_selector(".kgrid"); pg.wait_for_timeout(500); pg.screenshot(path=f"{OUT}/projects.png")
    # Arabic generation + RTL result
    pg.goto(BASE + "/#/studio"); pg.click("#langseg [data-l=ar]"); pg.wait_for_selector("#prompt"); pg.click("[data-ex=wedding]"); pg.wait_for_timeout(200)
    pg.click("#gen"); pg.wait_for_selector(".res-h", timeout=60000); pg.wait_for_timeout(1500); pg.screenshot(path=f"{OUT}/result_ar.png")
    # error state: too short prompt
    pg.goto(BASE + "/#/studio"); pg.fill("#prompt", "a"); pg.click("#gen"); pg.wait_for_timeout(300); print("SHORT ERR", pg.inner_text("#err")[:80])
    c.close()
    c, pg = ctx(390, 844)
    pg.goto(BASE + "/#/"); pg.wait_for_selector(".hero"); pg.wait_for_timeout(2500); pg.screenshot(path=f"{OUT}/m_home.png")
    pg.goto(BASE + "/#/studio"); pg.wait_for_selector("#prompt"); pg.screenshot(path=f"{OUT}/m_studio.png", full_page=True)
    pg.goto(BASE + "/#/projects"); pg.wait_for_selector(".kgrid"); pg.screenshot(path=f"{OUT}/m_projects.png")
    print("HSCROLL mobile:", pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
    b.close()
print("\n".join(sorted(set(errs))[:20]) or "no console errors")
