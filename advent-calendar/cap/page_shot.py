"""Pictures of the board's Advent Calendar settings page at a phone's size (adapted from
CheerLights Scenes' cap/page_shot.py). Reads only:
any save the page tries to send is caught here and never reaches the board.

    uvx --with playwright python cap/page_shot.py          # the page as the board has it
    uvx --with playwright python cap/page_shot.py --local  # with cheerlights/config.html
                                                           # from here in place of the board's

With --local the board's page is fetched as it is, and the plugin's part swapped for this
folder's config.html, its {{ }} filled in from the defaults, so a new layout can be seen
before it is installed. Saves cap/out/page_phone.png (or page_phone_local.png).
"""
import re
import sys

from playwright.sync_api import sync_playwright

LOCAL = "--local" in sys.argv
URL = "http://10.0.0.51/config?plugin=advent_calendar"
# before the plugin is installed, --local borrows this one's page and swaps the form
BASE = "http://10.0.0.51/config?plugin=cheerlights"
DEFAULTS = {"films_choice": "today", "open_hour": 6, "cheer_on": False, "test_on": True, "pretend": "2026-12-04T09:00",
            "status": lambda: "Door 13 is open today", "films_found": (1, 2, 3, 4, 13)}


def render(template):
    # just enough of the board's templates for this page
    class P:
        pass

    p = P()
    for k, v in DEFAULTS.items():
        setattr(p, k, v)
    for name in re.findall(r"placeholder\.(\w+)", template):
        if not hasattr(p, name):
            setattr(p, name, "")
    return re.sub(r"\{\{(.*?)\}\}", lambda m: str(eval(m.group(1), {"placeholder": p, "plugin": "advent_calendar"})), template)


def block_saves(route):
    if route.request.method == "POST":
        route.fulfill(status=200, body="OK")
    else:
        route.continue_()


def local_page():
    # the board's page, read once, with this folder's form in place of the board's, saved
    # here with a <base> so its stylesheet and pictures still come from the board
    import os
    import urllib.request

    html = urllib.request.urlopen(BASE, timeout=30).read().decode()
    mine = render(open("advent_calendar/config.html").read())
    start = html.index('<form method="post" action="/config?plugin=cheerlights"')
    end = html.index("</form>", start) + len("</form>")
    style = html.rfind("<style>", 0, start)
    if style != -1 and html.find("</style>", style) < start:
        start = style  # the old page's own style goes with it
    html = html[:start] + mine + html[end:]
    html = html.replace("<head>", '<head><base href="http://10.0.0.51/">', 1)
    path = os.path.abspath("cap/out/page_local.html")
    with open(path, "w") as f:
        f.write(html)
    return "file://" + path


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/chromium")
    page = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True)
    page.route("**/config?plugin=*", block_saves)
    page.goto(local_page() if LOCAL else URL, wait_until="load", timeout=60000)
    page.wait_for_timeout(2500)
    out = "cap/out/page_phone%s.png" % ("_local" if LOCAL else "")
    page.screenshot(path=out, full_page=True)
    browser.close()
print("saved", out)
