"""install.sh and uninstall.sh, in a temporary HOME with a pretend release."""

import hashlib
import os
import shutil
import subprocess
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
NAME = "BOXoBOX-linux-x86_64"
pytestmark = pytest.mark.skipif(os.name != "posix", reason="Linux install scripts")


def script(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{text}\n", "utf-8")
    path.chmod(0o755)
    return path


def release(folder: Path, version: str = "one") -> Path:
    """What an extracted release looks like, with small scripts for the programs."""
    top = folder / NAME
    script(top / "app" / "boxobox-studio", f"echo {version}")
    script(top / "app" / "tools" / "compiler" / "boxobox", 'echo "$RAMEN_ZIG $*"')
    script(top / "app" / "tools" / "zig" / "zig", "true")
    (top / "app" / "share").mkdir()
    (top / "app" / "share" / "boxobox-studio.svg").write_text("<svg/>", "utf-8")
    for name in ("install.sh", "uninstall.sh"):
        shutil.copy2(ROOT / name, top / name)
    shutil.copy2(ROOT / "uninstall.sh", top / "app" / "uninstall.sh")
    return top


@pytest.fixture
def home(tmp_path):
    folder = tmp_path / "my home"  # a space, to be sure
    folder.mkdir()
    return folder


def run(home: Path, file: Path, path: str = "", **extra) -> subprocess.CompletedProcess:
    env = {"HOME": str(home), "PATH": f"{path}:/usr/bin:/bin" if path else "/usr/bin:/bin", **extra}
    return subprocess.run(["bash", str(file)], env=env, capture_output=True, text=True, timeout=60)


def out(home: Path, *command) -> str:
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin"}
    return subprocess.run(command, env=env, capture_output=True, text=True, check=True).stdout.strip()


def test_install_and_uninstall(home, tmp_path):
    done = run(home, release(tmp_path) / "install.sh")
    assert done.returncode == 0, done.stderr
    app = home / ".local" / "share" / "boxobox"
    bin_ = home / ".local" / "bin"
    assert out(home, bin_ / "boxobox-studio") == "one"
    zig = app / "tools" / "zig" / "zig"
    assert out(home, bin_ / "boxobox", "build", "a b.rmn") == f"{zig} build a b.rmn"
    menu = home / ".local" / "share"
    entry = (menu / "applications" / "boxobox-studio.desktop").read_text("utf-8")
    assert "Name=BOXoBOX\n" in entry and f'Exec="{app}/boxobox-studio" %F' in entry
    assert "*.rmn" in (menu / "mime" / "packages" / "boxobox-studio.xml").read_text("utf-8")
    assert (menu / "icons/hicolor/scalable/apps/boxobox-studio.svg").is_file()

    removed = run(home, app / "uninstall.sh")
    assert removed.returncode == 0, removed.stderr
    left = [p for p in home.rglob("*") if p.is_file() and "boxobox" in p.name]
    assert not app.exists() and not left and not (bin_ / "boxobox-studio").is_symlink()


def test_a_second_install_replaces_the_app(home, tmp_path):
    assert run(home, release(tmp_path / "1", "one") / "install.sh").returncode == 0
    assert run(home, release(tmp_path / "2", "two") / "install.sh").returncode == 0
    assert out(home, home / ".local/bin/boxobox-studio") == "two"
    assert sorted(p.name for p in (home / ".local/share").glob("boxobox*")) == ["boxobox"]


def test_your_own_boxobox_is_never_touched(home, tmp_path):
    mine = script(home / ".local" / "bin" / "boxobox", "echo mine")
    before = mine.read_bytes()
    top = release(tmp_path)
    done = run(home, top / "install.sh")
    assert done.returncode == 0 and "Kept your own" in done.stdout
    assert run(home, top / "uninstall.sh").returncode == 0
    assert mine.read_bytes() == before


def test_the_compiler_installed_alone_is_never_written_over(home, tmp_path):
    program = script(home / ".local/share/boxobox-compiler/app/boxobox", "echo the compiler")
    before = program.read_bytes()
    link = home / ".local" / "bin" / "boxobox"
    link.parent.mkdir(parents=True)
    link.symlink_to(program)
    top = release(tmp_path)
    assert run(home, top / "install.sh").returncode == 0
    assert run(home, top / "uninstall.sh").returncode == 0
    assert link.is_symlink() and program.read_bytes() == before


def test_a_dead_link_of_the_compiler_is_replaced(home, tmp_path):
    link = home / ".local" / "bin" / "boxobox"
    link.parent.mkdir(parents=True)
    link.symlink_to(home / ".local/share/boxobox-compiler/app/boxobox")  # gone
    assert run(home, release(tmp_path) / "install.sh").returncode == 0
    assert not link.is_symlink()
    # The compiler's install.sh knows this file by exactly this second line.
    assert link.read_text("utf-8").splitlines()[1] == (
        "# Written by the BOXoBOX Studio installer. "
        "uninstall.sh removes only a file with this line."
    )


def test_a_folder_it_did_not_make_is_left_alone(home, tmp_path):
    keep = home / ".local" / "share" / "boxobox" / "keep.txt"
    keep.parent.mkdir(parents=True)
    keep.write_text("mine", "utf-8")
    top = release(tmp_path)
    assert run(home, top / "install.sh").returncode != 0
    assert run(home, top / "uninstall.sh").returncode == 0
    assert keep.read_text("utf-8") == "mine"


def test_the_missing_library_message(home, tmp_path):
    script(tmp_path / "fake" / "ldconfig", "echo 'libc.so.6 => /lib/libc.so.6'")
    done = run(home, release(tmp_path) / "install.sh", path=str(tmp_path / "fake"))
    assert "sudo apt install libxcb-cursor0" in done.stdout


def published(tmp_path: Path, spoil: bool = False) -> str:
    """A folder that plays the release page. Returns its address."""
    top = release(tmp_path / "build", "downloaded")
    site = tmp_path / "site"
    site.mkdir()
    archive = site / f"{NAME}.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(top, arcname=NAME)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (site / f"{NAME}.tar.gz.sha256").write_text(
        f"{'0' * 64 if spoil else digest}  {archive.name}\n", "utf-8"
    )
    return site.as_uri()


def clone(tmp_path: Path) -> Path:
    folder = tmp_path / "clone"
    folder.mkdir()
    shutil.copy2(ROOT / "install.sh", folder / "install.sh")
    (folder / "pyproject.toml").write_text("", "utf-8")
    return folder / "install.sh"


def test_a_git_clone_downloads_the_release(home, tmp_path):
    done = run(home, clone(tmp_path), BOXOBOX_RELEASE_URL=published(tmp_path))
    assert done.returncode == 0, done.stderr
    assert out(home, home / ".local/bin/boxobox-studio") == "downloaded"


def test_a_wrong_checksum_installs_nothing(home, tmp_path):
    done = run(home, clone(tmp_path), BOXOBOX_RELEASE_URL=published(tmp_path, spoil=True))
    assert done.returncode != 0 and "checksum" in done.stderr
    assert not (home / ".local").exists()
