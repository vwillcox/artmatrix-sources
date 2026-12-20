"""Validate the Pimoroni manifest and package only distributable files."""

import hashlib
import json
import os
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

FILES = ("__init__.py", "artsound.py", "cheer.py", "config.html", "thumbnail.png")


def build(plugin: Path, output: Path, tag: str | None = None) -> None:
    files = {}
    for name in (*FILES, "package.json"):
        path = plugin / name
        if path.is_symlink():
            raise ValueError(f"Install files must be regular files: {name}")
        files[name] = path.read_bytes()

    manifest = json.loads(files["package.json"])
    version = manifest["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError(f"Invalid plugin version {version!r}")
    if tag is not None and tag != f"v{version}":
        raise ValueError(f"Expected tag v{version}, got {tag}")
    urls = [[f"plugins/{plugin.name}/{name}", name] for name in FILES]
    if manifest["urls"] != urls:
        raise ValueError("Manifest urls must match the install files")

    # Match Pimoroni's ci/generate_packages.py and exclude the manifest itself.
    digest = hashlib.sha1()
    for name in sorted(FILES):
        digest.update(name.encode() + b"\0" + files[name])
    expected = digest.hexdigest()[:12]
    if manifest["hash"] != expected:
        raise ValueError(f"Update the package.json hash to {expected}")

    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(f"{plugin.name}/{name}", data)


if __name__ == "__main__":
    tag = (
        os.environ["GITHUB_REF_NAME"] if os.getenv("GITHUB_REF_TYPE") == "tag" else None
    )
    build(Path("luminous_tide"), Path("luminous_tide.zip"), tag)
