"""Exercise the install archive without a board or a network connection."""

import json
from pathlib import Path
from shutil import copytree
from zipfile import ZipFile

import pytest

from tools.package import build

SOURCE = Path(__file__).parents[1] / "luminous_tide"


def test_package_includes_only_install_files(tmp_path):
    plugin = copytree(SOURCE, tmp_path / "luminous_tide")
    (plugin / "config.json").write_text('{"data_url": "https://example.org/private"}')
    (plugin / ".DS_Store").write_bytes(b"ignored")
    version = json.loads((plugin / "package.json").read_text())["version"]
    output = tmp_path / "plugin.zip"
    build(plugin, output, tag=f"v{version}")
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {
            "luminous_tide/__init__.py",
            "luminous_tide/artsound.py",
            "luminous_tide/cheer.py",
            "luminous_tide/config.html",
            "luminous_tide/thumbnail.png",
            "luminous_tide/package.json",
        }
        for name in archive.namelist():
            assert archive.read(name) == (tmp_path / name).read_bytes()


def test_stale_manifest_stops_packaging(tmp_path):
    plugin = copytree(SOURCE, tmp_path / "luminous_tide")
    (plugin / "config.html").write_text("Updated settings")
    with pytest.raises(ValueError, match="hash"):
        build(plugin, tmp_path / "invalid.zip")


def test_mismatched_tag_stops_packaging(tmp_path):
    with pytest.raises(ValueError, match="tag"):
        build(SOURCE, tmp_path / "invalid.zip", tag="v99.0.0")


def test_manifest_cannot_add_a_file_to_the_archive(tmp_path):
    plugin = copytree(SOURCE, tmp_path / "luminous_tide")
    path = plugin / "package.json"
    manifest = json.loads(path.read_text())
    manifest["urls"].append(["plugins/luminous_tide/config.json", "config.json"])
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="urls"):
        build(plugin, tmp_path / "invalid.zip")
