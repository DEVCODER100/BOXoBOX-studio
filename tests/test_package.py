"""pack/add-compiler.sh, with an archive shaped like the compiler release."""

import hashlib
import os
import subprocess
import tarfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "pack" / "add-compiler.sh"
NAME = "boxobox-compiler-linux-x86_64"
pytestmark = pytest.mark.skipif(os.name != "posix", reason="Linux packaging")


def archive(folder: Path, top: str = NAME, digest: str = "") -> Path:
    source = folder / "source" / top
    (source / "app" / "_internal").mkdir(parents=True)
    (source / "app" / "licenses").mkdir()
    (source / "app" / "licenses" / "python.txt").write_text("notice", "utf-8")
    (source / "app" / "boxobox").write_text("#!/bin/sh\n", "utf-8")
    (source / "app" / "boxobox").chmod(0o755)
    (source / "app" / "_internal" / "library.so").write_text("x", "utf-8")
    (source / "BOXOBOX_RELEASE").write_text("boxobox-compiler 0.2.0, compiles RAMEN 0.9.1\n")
    (source / "LICENSE").write_text("MIT", "utf-8")
    result = folder / f"{NAME}.tar.gz"
    with tarfile.open(result, "w:gz") as tar:
        tar.add(source, arcname=top)
    digest = digest or hashlib.sha256(result.read_bytes()).hexdigest()
    Path(f"{result}.sha256").write_text(f"{digest}  {result.name}\n", "utf-8")
    return result


def add(file: Path, app: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(SCRIPT), str(file), str(app)],
                          capture_output=True, text=True, timeout=60)


def test_the_app_folder_is_taken_from_the_top_folder(tmp_path):
    app = tmp_path / "app"
    done = add(archive(tmp_path), app)
    assert done.returncode == 0, done.stderr
    assert os.access(app / "tools" / "compiler" / "boxobox", os.X_OK)
    assert (app / "tools" / "compiler" / "_internal" / "library.so").is_file()
    assert (app / "tools" / "compiler" / "BOXOBOX_RELEASE").is_file()
    assert (app / "tools" / "compiler" / "licenses" / "python.txt").read_text("utf-8") == "notice"
    assert (app / "licenses" / "compiler-LICENSE.txt").read_text("utf-8") == "MIT"


@pytest.mark.parametrize("change, message", [
    ({"top": "something-else"}, "app/boxobox"),
    ({"digest": "0" * 64}, "checksum"),
])
def test_a_wrong_archive_adds_nothing(tmp_path, change, message):
    done = add(archive(tmp_path, **change), tmp_path / "app")
    assert done.returncode != 0 and message in done.stderr
    assert not (tmp_path / "app").exists()
