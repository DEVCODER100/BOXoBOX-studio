"""The environment of the programs we start, and where the packed app keeps its own tools.

A packed app (PyInstaller) changes some variables for itself. `ramen`, `boxobox` and built
programs must not see those changes, or they may load the wrong libraries and crash.
"""

import os
import sys
from collections.abc import Mapping
from pathlib import Path

# Inside the packed app's folder.
COMPILER = Path("tools/compiler/boxobox")
ZIG = Path("tools/zig/zig")


def bundle_dir() -> Path | None:
    """The folder of the packed app, or None when running from source."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return None


def bundled_compiler() -> Path | None:
    folder = bundle_dir()
    return folder / COMPILER if folder else None


def child_environment(program: Path | str, env: Mapping[str, str] | None = None) -> dict[str, str]:
    """What `program` is started with."""
    result = dict(os.environ if env is None else env)
    folder = bundle_dir()
    if folder is None:
        return result
    original = result.pop("LD_LIBRARY_PATH_ORIG", None)
    if original is None:
        result.pop("LD_LIBRARY_PATH", None)
    else:
        result["LD_LIBRARY_PATH"] = original
    for name in [n for n in result if n.startswith(("_PYI_", "_MEIPASS"))]:
        del result[name]
    # Other variables that point into the app, such as QT_PLUGIN_PATH.
    inside = str(folder) + os.sep
    for name, value in list(result.items()):
        if name == "PATH" or str(folder) not in value:
            continue
        kept = [p for p in value.split(os.pathsep) if p != str(folder) and not p.startswith(inside)]
        if kept:
            result[name] = os.pathsep.join(kept)
        else:
            del result[name]
    if Path(program).resolve() == (folder / COMPILER).resolve():
        result["RAMEN_ZIG"] = str(folder / ZIG)
    return result
