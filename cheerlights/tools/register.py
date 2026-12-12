"""Makes a finished scene a full one: moves it from WIP to THEMES in __init__.py (so it is on
the tour), puts its button on the settings page before the tour's, and its row in the
README's table before the tour's.

    python3 tools/register.py NAME "Label" "What it shows, for the README."
"""
import os
import re
import sys

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
name, label, row = sys.argv[1], sys.argv[2], sys.argv[3]


def edit(path, change):
    p = os.path.join(HERE, path)
    with open(p) as f:
        s = f.read()
    t = change(s)
    if t != s:
        with open(p, "w") as f:
            f.write(t)
        print("updated", path)


def init(s):
    m = re.search(r'^WIP = \((.*)\)$', s, re.M)
    wip = [w.strip().strip('"') for w in m.group(1).split(",") if w.strip()]
    if name not in wip:
        return s
    wip.remove(name)
    s = s[:m.start()] + "WIP = (%s)" % ", ".join('"%s"' % w for w in wip) + ("," if len(wip) == 1 else "") + s[m.end():]
    if len(wip) == 1:
        s = s.replace('WIP = ("%s"),' % wip[0], 'WIP = ("%s",)' % wip[0])
    m = re.search(r'^THEMES = \((.*)\)$', s, re.M)
    return s[:m.end() - 1] + ', "%s")' % name + s[m.end():]


def page(s):
    if 'value="%s"' % name in s:
        return s
    tour = '      <label class="wide">'
    button = ('      <label><input type="radio" name="theme" value="%s" {{ "checked" if placeholder.theme_choice == "%s" else "" }}>%s</label>\n'
              % (name, name, label))
    return s.replace(tour, button + tour, 1)


def readme(s):
    line = "| %s | %s |\n" % (label, row)
    if line in s:
        return s
    return s.replace("| Tour |", line + "| Tour |", 1)


edit("cheerlights/__init__.py", init)
edit("cheerlights/config.html", page)
edit("README.md", readme)
