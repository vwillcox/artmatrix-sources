# The same board run as plugin.py, but with every cave dark (lit only by the digger's
# lamp), to time the lamp. Settings are forced here in memory; nothing is saved.
#
#   TIME=75 cap/run.sh dark.py
import plugin_config as _pc

_orig = _pc.plugin_config


def _forced(name, defaults):
    cfg = _orig(name, defaults)
    cfg["dark"] = "always"
    return cfg


_pc.plugin_config = _forced
SECONDS = 40
exec(open("/remote/cap/plugin.py").read())
