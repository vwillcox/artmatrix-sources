"""Takes a picture of the board's Coral Reefs settings page. Reads only: any save the
page tries to send is caught here and never reaches the board.

    uvx --with playwright python cap/page_shot.py
"""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/chromium")
    page = browser.new_page(viewport={"width": 700, "height": 1000})
    page.route("**/config?plugin=coral_reefs", lambda r: r.fulfill(status=200, body="OK") if r.request.method == "POST" else r.continue_())
    page.goto("http://10.0.0.51/config?plugin=coral_reefs", wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(1500)
    page.screenshot(path="cap/out/page.png", full_page=True)
    browser.close()
print("saved cap/out/page.png")
