"""Collect the licence texts of what is packed: licences.py OUTPUT_FOLDER LIBRARIES_FILE."""

import shutil
import subprocess
import sys
import sysconfig
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMMON = Path("/usr/share/common-licenses")  # on Ubuntu and Mint

QT_NOTE = """BOXoBOX Studio uses Qt and PySide6 {version} under the GNU LGPL version 3
(LGPL-3.0.txt, which builds on GPL-3.0.txt).

The Qt and PySide6 libraries are separate files in the folder _internal/. You may replace
them with your own builds. Their source code:
  https://download.qt.io/official_releases/qt/
  https://code.qt.io/cgit/pyside/pyside-setup.git/
Qt contains third party code: https://doc.qt.io/qt-6/licenses-used-in-qt.html
"""


def package_of(library: str) -> str | None:
    """The system package a file belongs to."""
    path = Path(library)
    names = {str(path), str(path.resolve())}
    names |= {n.removeprefix("/usr") for n in names}
    for name in sorted(names):
        answer = subprocess.run(["dpkg", "-S", name], capture_output=True, text=True)
        if answer.returncode == 0:
            return answer.stdout.split(":")[0]
    return None


def main(folder: Path, libraries: Path) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "LICENSE", folder / "boxobox-studio-LICENSE.txt")
    for font in (ROOT / "src/studio/assets/fonts").glob("*LICENSE.txt"):
        shutil.copy(font, folder / font.name)

    for name in ("LGPL-3", "GPL-3"):
        shutil.copyfile(COMMON / name, folder / f"{name}.0.txt")
    version = distribution("PySide6-Essentials").version
    (folder / "qt-and-pyside6.txt").write_text(QT_NOTE.format(version=version), "utf-8")

    python = f"python{sys.version_info.major}.{sys.version_info.minor}"
    texts = [Path(sysconfig.get_path("stdlib"), "LICENSE.txt"), Path("/usr/share/doc", python, "copyright")]
    shutil.copyfile(next(t for t in texts if t.is_file()), folder / "python-LICENSE.txt")

    installer = distribution("pyinstaller")
    copying = next(f for f in installer.files if f.name == "COPYING.txt")
    shutil.copyfile(installer.locate_file(copying), folder / "pyinstaller-COPYING.txt")

    # The system libraries that PyInstaller took along.
    system = folder / "libraries"
    system.mkdir(exist_ok=True)
    unknown = []
    for library in libraries.read_text("utf-8").splitlines():
        if not library.startswith(("/usr/lib/", "/lib/")) or "/python3" in library:
            continue
        package = package_of(library)
        copyright_file = Path("/usr/share/doc", package or "?", "copyright")
        if copyright_file.is_file():
            shutil.copyfile(copyright_file, system / f"{package}.txt")
        else:
            unknown.append(library)
    # Qt's wheel brings its own ICU. Its licence is the same as that of the system's ICU.
    for copyright_file in Path("/usr/share/doc").glob("libicu[0-9]*/copyright"):
        shutil.copyfile(copyright_file, system / "icu.txt")
        break
    else:
        unknown.append("ICU (install a libicu package)")
    if unknown:
        print("No licence text found for:", *unknown, sep="\n  ", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
