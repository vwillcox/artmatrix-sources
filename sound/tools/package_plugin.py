#!/usr/bin/env python3
"""Rewrites a plugin's package.json (file list and hash) with artmatrix-plugins' own
generator, without touching that repository, after setting the version and description.

    python3 sound/tools/package_plugin.py seaside/seaside 0.3.0 "new description"
"""
import importlib.util
import json
import os
import sys
from pathlib import Path

plugin = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location(
    "generate_packages", Path(os.path.expanduser("~/Projects/artmatrix-plugins")) / "ci" / "generate_packages.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)
path = plugin / gen.MANIFEST_NAME
m = json.loads(path.read_text())
if len(sys.argv) > 2:
    m["version"] = sys.argv[2]
if len(sys.argv) > 3:
    m["description"] = sys.argv[3]
path.write_text(json.dumps(m, indent=2) + "\n")
manifest = gen.manifest_for(plugin)
path.write_text(gen.serialise(manifest))
print(f"{plugin.name}: {manifest['version']}, {len(manifest['urls'])} files, "
      f"{gen.total_bytes(plugin) / 1024:.1f} kB, hash {manifest['hash']}")
