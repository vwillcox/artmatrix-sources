#!/usr/bin/env python3
"""Builds one Art Matrix plugin repository holding all of your own plugins, laid
out exactly as the firmware reads Pimoroni's: index.json at the top, then a
folder per plugin with its files and a package.json listing them.

    python3 build_repo.py                 # build into ~/Projects/artmatrix-my-plugins
    python3 build_repo.py --dry-run       # check everything, write nothing
    python3 build_repo.py --build         # run each project's tools/build.sh first

Where the plugins come from:
  * every project folder in artmatrix-sources (the repository this script is in,
    one folder per plugin project): each folder in it holding an
    __init__.py and a package.json is a plugin. Its build/<folder> output is used
    when there is one (the .mpy files the board runs), otherwise the folder
    itself. tools/, previews/, cap/, sim/ and the rest are never looked in.
  * Rail Clock and Mandelbrot, from the artmatrix-plugins clone.

The name, version, description, author, category and requires_internet come from
each plugin's own package.json. The file list and hash are worked out again from
what is shipped, as Pimoroni's ci/generate_packages.py does, except that .mpy
files are shipped. The firmware offers an update whenever the hash in the index
differs from the one in the installed package.json.

A plugin whose folder name is already in Pimoroni's index is left out: the board
installs and updates that name from the official repository, never from this
one. Nothing is written unless every plugin passes its checks.
"""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

HOME = Path.home()
PROJECTS = HOME / "Projects"
# artmatrix-sources: this script lives in its repo-tools/ folder
SOURCES = Path(__file__).resolve().parent.parent
PLUGINS_REPO = PROJECTS / "artmatrix-plugins"
OUTPUT = PROJECTS / "artmatrix-my-plugins"

# Plugins that live in the artmatrix-plugins clone rather than a project of their own
FROM_PLUGINS_REPO = ("rail_clock", "mandelbrot")

# artmatrix-sources folders that aren't plugin projects
NOT_PROJECTS = {"repo-tools"}

# Folders in a project that never hold a plugin, whatever is in them
NOT_PLUGIN_DIRS = {"build", "tools", "previews", "cap", "sim", "shots", "levels", "data", "docs", "ci", "mock"}

# Pimoroni's index on its main branch, as last fetched into the clone
OFFICIAL_REF = "upstream/main"

# As ci/generate_packages.py in artmatrix-plugins, except .mpy files ship
MANIFEST_NAME = "package.json"
INDEX_NAME = "index.json"
INITIAL_VERSION = "1.0.0"
HASH_LENGTH = 12
TARGET_PREFIX = "plugins"
THUMBNAIL = "thumbnail.png"
DETAILS = ("description", "author", "category")
CATEGORIES = ("Information", "Visualisations", "Scenes", "Interactive", "3D")
DESCRIPTION_MAX = 60
EXCLUDE_NAMES = {MANIFEST_NAME, "config.json", ".DS_Store", "Thumbs.db"}
EXCLUDE_SUFFIXES = {".pyc", ".swp"}
EXCLUDE_TAILS = ("_tokens.json",)
EXCLUDE_DIRS = {"__pycache__", ".ruff_cache", ".git"}
SIZE_WARN_BYTES = 256 * 1024

# What the firmware accepts from an extra repository (firmware/main.py)
NAME_PATTERN = re.compile(r"[A-Za-z0-9_]{1,40}")
REPO_INDEX_MAX = 64 * 1024


class Plugin:
    def __init__(self, name, origin, folder, source):
        self.name = name          # folder name, the plugin's name on the board
        self.origin = origin      # the project it came from, for messages
        self.folder = folder      # what ships: build/<name> or the source folder
        self.source = source      # the source folder, whose package.json is the truth
        self.files = []
        self.manifest = None

    @property
    def built(self):
        return self.folder != self.source


def is_plugin_folder(path):
    return (path.is_dir() and not path.name.startswith(".") and path.name not in NOT_PLUGIN_DIRS
            and (path / "__init__.py").is_file() and (path / MANIFEST_NAME).is_file())


def has_init(folder):
    return (folder / "__init__.py").is_file() or (folder / "__init__.mpy").is_file()


def find_plugins(projects, plugins_repo, skip):
    found = []
    for project in sorted(projects.iterdir()):
        if not project.is_dir() or project.name in NOT_PROJECTS or project.name.startswith("."):
            continue
        for folder in sorted(project.iterdir()):
            if not is_plugin_folder(folder) or folder.name in skip:
                continue
            build = project / "build" / folder.name
            shipped = build if build.is_dir() and has_init(build) else folder
            found.append(Plugin(folder.name, project.name, shipped, folder))

    for name in FROM_PLUGINS_REPO:
        folder = plugins_repo / name
        if name in skip:
            continue
        if is_plugin_folder(folder):
            found.append(Plugin(name, plugins_repo.name, folder, folder))
        else:
            print(f"warning: {folder} isn't there or isn't a plugin, so {name} is left out", file=sys.stderr)
    return found


def is_shippable(path, folder):
    if path.name in EXCLUDE_NAMES or path.suffix in EXCLUDE_SUFFIXES or path.name.startswith("."):
        return False
    if any(path.name.endswith(tail) for tail in EXCLUDE_TAILS):
        return False
    return not any(part in EXCLUDE_DIRS or part.startswith(".") for part in path.relative_to(folder).parts[:-1])


def shippable_files(folder):
    files = [path for path in folder.rglob("*") if path.is_file() and is_shippable(path, folder)]
    return sorted(path.relative_to(folder).as_posix() for path in files)


def files_hash(folder, files):
    # the same digest ci/generate_packages.py makes, over the files that ship
    digest = hashlib.sha1()
    for path in files:
        digest.update(path.encode() + b"\0" + (folder / path).read_bytes())
    return digest.hexdigest()[:HASH_LENGTH]


def manifest_for(plugin, problems, warnings):
    """package.json as the firmware reads it, in generate_packages.py's field order."""
    try:
        meta = json.loads((plugin.source / MANIFEST_NAME).read_text())
    except (OSError, ValueError) as e:
        problems.append(f"{plugin.name}: can't read {plugin.source / MANIFEST_NAME}: {e}")
        return None

    manifest = {}
    name = meta.get("name")
    manifest["name"] = name if isinstance(name, str) and name.strip() else \
        " ".join(word[:1].upper() + word[1:] for word in plugin.name.split("_"))
    version = meta.get("version")
    manifest["version"] = version if isinstance(version, str) and version else INITIAL_VERSION
    manifest["hash"] = files_hash(plugin.folder, plugin.files)

    for field in DETAILS:
        value = meta.get(field)
        if isinstance(value, str) and value.strip():
            manifest[field] = value
        else:
            problems.append(f"{plugin.name}: no {field} in {plugin.source / MANIFEST_NAME}")

    if isinstance(meta.get("requires_internet"), bool):
        manifest["requires_internet"] = meta["requires_internet"]
    else:
        problems.append(f"{plugin.name}: no requires_internet (true or false) in {plugin.source / MANIFEST_NAME}")

    category = manifest.get("category")
    if category and category not in CATEGORIES:
        problems.append(f"{plugin.name}: category {category!r} isn't one of {', '.join(CATEGORIES)}")

    description = manifest.get("description", "")
    if len(description) > DESCRIPTION_MAX:
        warnings.append(f"{plugin.name}: description is {len(description)} characters, "
                        f"the install page's card shows about {DESCRIPTION_MAX}")

    manifest["urls"] = [[f"{TARGET_PREFIX}/{plugin.name}/{path}", path] for path in plugin.files]
    return manifest


def check_build(plugin, problems, warnings):
    """A build that's missing a source file is refused, and one older than its source reported."""
    if not plugin.built:
        return

    built = set(plugin.files)
    newest_source = 0
    for path in shippable_files(plugin.source):
        newest_source = max(newest_source, (plugin.source / path).stat().st_mtime)
        mpy = path[:-3] + ".mpy" if path.endswith(".py") else None
        if path not in built and mpy not in built:
            problems.append(f"{plugin.name}: build/{plugin.name} has no {path} or its .mpy, "
                            f"run {plugin.origin}/tools/build.sh")

    for path in plugin.files:
        stem = path[:-4] + ".py" if path.endswith(".mpy") else path
        if not (plugin.source / stem).is_file() and not (plugin.source / path).is_file():
            warnings.append(f"{plugin.name}: build/{plugin.name}/{path} has no source any more, "
                            f"run {plugin.origin}/tools/build.sh")

    oldest_build = min((plugin.folder / path).stat().st_mtime for path in plugin.files)
    if newest_source > oldest_build:
        warnings.append(f"{plugin.name}: the source is newer than build/{plugin.name}, "
                        f"run {plugin.origin}/tools/build.sh (or pass --build)")


def check_python(plugin, problems):
    for path in plugin.files:
        if path.endswith(".py"):
            try:
                compile((plugin.folder / path).read_bytes(), str(plugin.folder / path), "exec")
            except SyntaxError as e:
                problems.append(f"{plugin.name}: {path} doesn't compile: {e}")


def check_mpy_cross(plugin, problems):
    # the board's own compiler, as the projects' build.sh scripts run it
    with tempfile.TemporaryDirectory() as scratch:
        for path in plugin.files:
            if not path.endswith(".py"):
                continue
            result = subprocess.run(
                ["uvx", "--from", "mpy-cross==1.29.0.post2", "mpy-cross", "-march=armv7emsp",
                 "-o", str(Path(scratch) / "check.mpy"), str(plugin.folder / path)],
                capture_output=True, text=True)
            if result.returncode:
                problems.append(f"{plugin.name}: mpy-cross rejects {path}: {result.stderr.strip()}")


def load_official_index(where, plugins_repo):
    """Pimoroni's index, from a file, a URL, or the clone's upstream/main."""
    try:
        if where and where.startswith(("http://", "https://")):
            with urllib.request.urlopen(where, timeout=20) as response:
                return json.load(response), where
        if where:
            return json.loads(Path(where).expanduser().read_text()), where
        text = subprocess.run(["git", "-C", str(plugins_repo), "show", f"{OFFICIAL_REF}:{INDEX_NAME}"],
                              capture_output=True, text=True, check=True).stdout
        return json.loads(text), f"{plugins_repo.name} {OFFICIAL_REF} (as last fetched)"
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print(f"warning: couldn't read Pimoroni's index ({e}), so names aren't checked against it",
              file=sys.stderr)
        return None, None


def index_for(plugins):
    ordered = sorted(plugins, key=lambda plugin: plugin.name)
    return {"plugins": {plugin.name: plugin.manifest["name"] for plugin in ordered},
            "details": {plugin.name: {**{field: plugin.manifest.get(field) for field in DETAILS},
                                      "hash": plugin.manifest["hash"]}
                        for plugin in ordered}}


def serialise(data):
    return json.dumps(data, indent=2) + "\n"


def validate_index(index, root):
    """The official repository's rules, plus what the firmware asks of an extra one."""
    problems = []
    catalogue = index.get("plugins")
    details = index.get("details")
    if not isinstance(catalogue, dict) or not catalogue:
        return ["'plugins' is missing or empty"]
    if not isinstance(details, dict):
        return ["'details' is missing"]
    if list(catalogue) != sorted(catalogue):
        problems.append("'plugins' is not sorted")
    if len(serialise(index).encode()) > REPO_INDEX_MAX:
        problems.append(f"{INDEX_NAME} is over {REPO_INDEX_MAX // 1024} kB, which the board skips")

    for name, display in catalogue.items():
        if not NAME_PATTERN.fullmatch(name):
            problems.append(f"{name!r}: the board only takes letters, digits and _ in a folder name")
        if not isinstance(display, str) or not display.strip():
            problems.append(f"{name}: no display name")
        entry = details.get(name)
        if not isinstance(entry, dict):
            problems.append(f"{name}: no entry in 'details'")
            continue
        for field in (*DETAILS, "hash"):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                problems.append(f"{name}: no {field} in 'details'")

        folder = root / name
        try:
            manifest = json.loads((folder / MANIFEST_NAME).read_text())
        except (OSError, ValueError):
            problems.append(f"{name}: no readable {name}/{MANIFEST_NAME}")
            continue
        sources = []
        for dest, src in manifest.get("urls", []):
            # install_plugin() refuses anything else, and keeps user files by src
            prefix = f"{TARGET_PREFIX}/{name}/"
            if not dest.startswith(prefix) or ".." in dest or dest[len(prefix):] != src:
                problems.append(f"{name}: url {dest} -> {src} isn't one the board installs")
            if not (folder / src).is_file():
                problems.append(f"{name}: {src} is listed but missing")
            sources.append(src)
        if files_hash(folder, sources) != manifest.get("hash") or manifest.get("hash") != entry.get("hash"):
            problems.append(f"{name}: hash doesn't match its files")
    return problems


def raw_url(output):
    """The address to give the board, from the output repository's GitHub remote."""
    try:
        remote = subprocess.run(["git", "-C", str(output), "remote", "get-url", "origin"],
                                capture_output=True, text=True, check=True).stdout.strip()
        branch = subprocess.run(["git", "-C", str(output), "branch", "--show-current"],
                                capture_output=True, text=True, check=True).stdout.strip() or "main"
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?$", remote)
    if not match:
        return None
    return f"https://raw.githubusercontent.com/{match[1]}/{match[2]}/refs/heads/{branch}"


def write_output(output, plugins, index):
    output.mkdir(parents=True, exist_ok=True)
    wanted = {plugin.name for plugin in plugins}

    # plugin folders from an earlier build that are no longer wanted; nothing else is touched
    for folder in sorted(output.iterdir()):
        if folder.is_dir() and not folder.name.startswith(".") and folder.name not in wanted \
                and (folder / MANIFEST_NAME).is_file():
            print(f"removing {folder.name}, no longer built")
            shutil.rmtree(folder)

    for plugin in plugins:
        target = output / plugin.name
        staging = output / f".{plugin.name}.new"
        if staging.exists():
            shutil.rmtree(staging)
        for path in plugin.files:
            (staging / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(plugin.folder / path, staging / path)
        (staging / MANIFEST_NAME).write_text(serialise(plugin.manifest))
        if target.exists():
            shutil.rmtree(target)
        staging.rename(target)

    (output / INDEX_NAME).write_text(serialise(index))

    # served byte for byte, or every hash would be wrong
    attributes = output / ".gitattributes"
    if not attributes.exists():
        attributes.write_text("* -text\n")

    write_notices(output, index)


README = """# Art Matrix plugins

Plugins for the [Pimoroni Art Matrix](https://shop.pimoroni.com/products/artmatrix), a 128x128
LED panel. To install them from the board's settings page, add this repository under
**Advanced settings > Plugin Repositories**:

    {url}

Then they appear under "Discover more plugins". This repository is built by `build_repo.py`;
edit the projects it builds from, not the folders here.

The Plugin Repositories setting isn't in Pimoroni's own firmware. It comes from my custom
firmware, [vwillcox/artmatrix](https://github.com/vwillcox/artmatrix): Pimoroni's v1.0.0 plus
extra plugin repositories. It installs just like Pimoroni's firmware: drag a `.uf2` from the
[latest release](https://github.com/vwillcox/artmatrix/releases/latest) onto the board. The
firmware-only file keeps your Wi-Fi details, settings and plugins. The
[guide](https://github.com/vwillcox/artmatrix/blob/main/docs/custom-firmware.md) has the details.

## Plugins

{plugins}

## Licences

The plugins are under the MIT licence in `LICENSE`. Fonts ship with their own SIL Open Font
Licence files in the plugin folders. Santa Tracker's route (`santa_tracker/route.bin` and
`route.txt`) is cut down from the route in Google's Santa Tracker for Android (`santa.json`),
Copyright 2019 Google LLC, under the Apache License 2.0 in `LICENSE-santa-route`.
"""


def write_notices(output, index):
    # the repository's README and licences, written once each, so later edits are kept
    projects = SOURCES
    licence = output / "LICENSE"
    if not licence.exists():
        shutil.copyfile(projects / "vortex" / "LICENSE", licence)
    route = output / "LICENSE-santa-route"
    if (output / "santa_tracker").is_dir() and not route.exists():
        shutil.copyfile(projects / "santa-tracker" / "LICENSE-route", route)
    readme = output / "README.md"
    if not readme.exists():
        names = index["plugins"]
        details = index.get("details", {})
        rows = "\n".join("- **%s**: %s" % (names[k], details.get(k, {}).get("description", ""))
                          for k in sorted(names, key=lambda k: names[k].lower()))
        url = "https://github.com/vwillcox/artmatrix-my-plugins"
        readme.write_text(README.format(url=url, plugins=rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=OUTPUT, help=f"where to build it (default {OUTPUT})")
    parser.add_argument("--projects", type=Path, default=SOURCES,
                        help=f"the folder holding the plugin projects (default {SOURCES})")
    parser.add_argument("--plugins-repo", type=Path, default=PLUGINS_REPO, help="the artmatrix-plugins clone")
    parser.add_argument("--official-index", help=f"Pimoroni's index.json as a file or URL "
                                                 f"(default: {OFFICIAL_REF} in the artmatrix-plugins clone)")
    parser.add_argument("--skip", action="append", default=[], metavar="NAME", help="leave a plugin out (repeatable)")
    parser.add_argument("--build", action="store_true", help="run each project's tools/build.sh first")
    parser.add_argument("--mpy-check", action="store_true", help="also compile every shipped .py with mpy-cross 1.29")
    parser.add_argument("--dry-run", action="store_true", help="check and report, write nothing")
    args = parser.parse_args()

    output = args.out.expanduser().resolve()
    projects = args.projects.expanduser().resolve()
    plugins_repo = args.plugins_repo.expanduser().resolve()

    plugins = find_plugins(projects, plugins_repo, set(args.skip))

    if args.build:
        # only the projects that ship a build/<plugin>: Santa Tracker's build.sh renders
        # its films in Blender, and its plugin ships from the source folder
        for project in sorted({plugin.folder.parent.parent for plugin in plugins if plugin.built}):
            script = project / "tools" / "build.sh"
            if not script.is_file():
                continue
            print(f"building {project.name}")
            if subprocess.run(["bash", str(script)], cwd=project, stdout=subprocess.DEVNULL).returncode:
                print(f"error: {script} failed", file=sys.stderr)
                return 1
    problems, warnings, notes = [], [], []

    # one folder name, one plugin: the board keeps them all in /lib/plugins/<name>
    seen = {}
    for plugin in plugins:
        if plugin.name in seen:
            problems.append(f"{plugin.name} is in both {seen[plugin.name].origin} and {plugin.origin}, "
                            f"--skip one or rename a folder")
        seen[plugin.name] = plugin

    official, official_from = load_official_index(args.official_index, plugins_repo)
    official_plugins = official.get("plugins", {}) if isinstance(official, dict) else {}
    kept = []
    for plugin in plugins:
        if plugin.name in official_plugins:
            notes.append(f"{plugin.name} ({plugin.origin}) is left out: Pimoroni's index has it, and the board "
                         f"installs and updates that name from there")
            continue
        kept.append(plugin)
    plugins = kept

    official_names = {name.lower(): folder for folder, name in official_plugins.items() if isinstance(name, str)}
    own_names = {}

    for plugin in plugins:
        if not NAME_PATTERN.fullmatch(plugin.name):
            problems.append(f"{plugin.name}: the board only takes letters, digits and _ in a folder name")
        plugin.files = shippable_files(plugin.folder)
        if not has_init(plugin.folder):
            problems.append(f"{plugin.name}: no __init__.py in {plugin.folder}")
        check_build(plugin, problems, warnings)
        check_python(plugin, problems)
        if args.mpy_check:
            check_mpy_cross(plugin, problems)
        if THUMBNAIL not in plugin.files:
            warnings.append(f"{plugin.name}: no {THUMBNAIL}, the install page shows a letter instead")
        plugin.manifest = manifest_for(plugin, problems, warnings)
        if not plugin.manifest:
            continue
        display = plugin.manifest["name"].lower()
        if display in own_names:
            warnings.append(f"{plugin.name} and {own_names[display]} are both called {plugin.manifest['name']!r}")
        own_names[display] = plugin.name
        if display in official_names:
            warnings.append(f"{plugin.name}: Pimoroni's {official_names[display]} "
                            f"has the same name, {plugin.manifest['name']!r}")

    if problems:
        print("\nNothing written, as these need fixing first:", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        return 1

    index = index_for(plugins)

    print(f"{'plugin':<16} {'from':<26} {'ships':<7} {'files':>5} {'size':>9}  hash")
    for plugin in sorted(plugins, key=lambda plugin: plugin.name):
        size = sum((plugin.folder / path).stat().st_size for path in plugin.files)
        flag = "  <-- large, slow to install" if size > SIZE_WARN_BYTES else ""
        print(f"{plugin.name:<16} {plugin.origin:<26} {'build' if plugin.built else 'source':<7} "
              f"{len(plugin.files):>5} {size / 1024:>7.1f}kB  {plugin.manifest['hash']}{flag}")
    print(f"\n{len(plugins)} plugins, checked against {official_from or 'nothing'}")

    for note in notes:
        print(f"note: {note}")
    for warning in warnings:
        print(f"warning: {warning}")

    if args.dry_run:
        print("\n--dry-run, so nothing was written")
        return 0

    write_output(output, plugins, index)
    problems = validate_index(json.loads((output / INDEX_NAME).read_text()), output)
    if problems:
        print(f"\n{output / INDEX_NAME} doesn't validate:", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        return 1

    print(f"\nWrote {output}, {INDEX_NAME} validates")
    url = raw_url(output)
    if url:
        print(f"Once pushed, give the board: {url}")
    else:
        print("Push it to a public GitHub repository, then give the board "
              "https://raw.githubusercontent.com/<you>/<repository>/refs/heads/main")
    return 0


if __name__ == "__main__":
    sys.exit(main())
