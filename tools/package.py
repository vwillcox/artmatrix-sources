"""Writes seaside/package.json the way the artmatrix-plugins catalogue does (file list and
hash), using that repository's own generator, without touching it.

    python3 tools/package.py [path to artmatrix-plugins]
"""

import importlib.util
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
plugins_repo = Path(sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Projects/artmatrix-plugins"))
spec = importlib.util.spec_from_file_location("generate_packages", plugins_repo / "ci" / "generate_packages.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

plugin = HERE / "seaside"
if not (plugin / gen.MANIFEST_NAME).exists():
    (plugin / gen.MANIFEST_NAME).write_text(json.dumps({
        "name": "Seaside",
        "version": "0.1.0",
        "description": "A calm sunny shore: waves lap in over golden sand, which glistens wet and slowly dries. A new scene each time",
        "author": "Vincent Willcox",
        "category": "Scenes",
        "requires_internet": False,
    }, indent=2) + "\n")
manifest = gen.manifest_for(plugin)
(plugin / gen.MANIFEST_NAME).write_text(gen.serialise(manifest))
size = gen.total_bytes(plugin)
print(f"{len(manifest['urls'])} files, {size / 1024:.1f} kB, hash {manifest['hash']}")
