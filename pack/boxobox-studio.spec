# PyInstaller: the app as a folder. Run it through pack/package.sh.
import subprocess
from pathlib import Path

root = Path(SPECPATH).parent

analysis = Analysis(
    [str(root / "pack" / "entry.py")],
    pathex=[str(root / "src")],
    datas=[(str(root / "src" / "studio" / "assets"), "studio/assets")],
    excludes=["tkinter", "pytest"],
)


def needs(file):
    """The shared libraries that `file` is linked with."""
    text = subprocess.run(["objdump", "-p", file], capture_output=True, text=True).stdout
    return [line.split()[1] for line in text.splitlines() if line.strip().startswith("NEEDED")]


# Left to the system. libxcb-cursor: install.sh asks for it if it is missing. libstdc++ and
# libgcc: graphics drivers of a newer system need its own, newer ones. GTK: the app has its
# own look, and a GTK taken from the build machine may not fit the user's.
system = ("libxcb-cursor", "libstdc++", "libgcc_s", "libqgtk3")
binaries = [b for b in analysis.binaries if not Path(b[0]).name.startswith(system)]

# Then drop the libraries that only GTK needed: keep what is still linked from somewhere.
# Libraries that were collected for others lie directly in the folder.
loose = {dest: src for dest, src, _ in binaries if "/" not in dest}
keep = {dest for dest in loose if dest.startswith("libpython")}
todo = [src for dest, src, _ in binaries if "/" in dest or dest in keep]
while todo:
    for name in needs(todo.pop()):
        if name in loose and name not in keep:
            keep.add(name)
            todo.append(loose[name])
analysis.binaries = [b for b in binaries if "/" in b[0] or b[0] in keep]

# For pack/licences.py: where each packed library came from.
Path(DISTPATH).mkdir(parents=True, exist_ok=True)
Path(DISTPATH, "libraries.txt").write_text("".join(f"{src}\n" for _, src, _ in analysis.binaries))

python = PYZ(analysis.pure)
program = EXE(
    python, analysis.scripts, exclude_binaries=True, name="boxobox-studio",
    console=True, strip=False, upx=False,
)
COLLECT(program, analysis.binaries, analysis.datas, name="app", strip=False, upx=False)
