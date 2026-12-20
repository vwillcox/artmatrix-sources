"""A picture of Gingerbread Clock's settings page at a phone's size, made on this computer
from the firmware's own page template and stylesheet (~/Projects/artmatrix/firmware/html)
with gingerbread_clock/config.html in it. Turns the CheerLights switch on and checks what
the page would post (caught here, nothing is sent anywhere).

    uv run --with playwright python cap/page_shot.py

Saves cap/out/page_phone.png.
"""
import os
import re
import urllib.parse

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FW = os.path.expanduser("~/Projects/artmatrix/firmware/html")


class P:
    twelve = False
    icing = "white"
    cheer = False
    demo = False


def fill(template, **names):
    return re.sub(r"\{\{(.*?)\}\}", lambda m: str(eval(m.group(1), names)), template, flags=re.S)


page_html = open(os.path.join(FW, "config.html")).read()
mine = fill(open(os.path.join(ROOT, "gingerbread_clock", "config.html")).read(), placeholder=P, plugin="gingerbread_clock")
page_html = page_html.replace('{{ render_template(config_page, plugin=plugin, placeholder=placeholder) }}', mine)
page_html = re.sub(r"\{\{ render_template\(\"html/reset-defaults.html\".*?\}\}", "", page_html)
page_html = page_html.replace("{{name}}", "Gingerbread Clock")
path = os.path.join(ROOT, "cap", "out", "page.html")
os.makedirs(os.path.dirname(path), exist_ok=True)
open(path, "w").write(page_html)

posts = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path="/usr/bin/chromium")
    pg = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)

    def serve(route):
        # a pretend board: the page, the firmware's static files, saves caught
        url = urllib.parse.urlparse(route.request.url)
        if route.request.method == "POST":
            posts.append(urllib.parse.parse_qs(route.request.post_data or ""))
            route.fulfill(status=200, body="OK")
        elif url.path.startswith("/static/"):
            route.fulfill(path=os.path.join(FW, url.path[1:]))
        else:
            route.fulfill(path=path, content_type="text/html")

    pg.route("http://board.test/**", serve)
    pg.goto("http://board.test/config?plugin=gingerbread_clock")
    pg.wait_for_timeout(300)
    print("page wider than the phone:", pg.evaluate("document.documentElement.scrollWidth > innerWidth"))
    pg.click("input[name=cheer]")
    pg.wait_for_timeout(500)
    pg.screenshot(path=os.path.join(ROOT, "cap", "out", "page_phone.png"), full_page=True)
    browser.close()
print("posted:", posts)
