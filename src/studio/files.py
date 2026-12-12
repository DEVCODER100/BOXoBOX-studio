"""Reading and writing source files, without losing anything."""

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile

BOM = b"\xef\xbb\xbf"
LARGE_BYTES = 2_000_000  # a larger file is only opened after a question


class FileError(Exception):
    """A file could not be read or written. The text says why, for the user."""


@dataclass
class FileText:
    text: str  # always with "\n" line ends
    newline: str  # what the file really uses
    bom: bool
    data: bytes  # the file as it is on disk


def read(path: Path) -> FileText:
    try:
        if not path.is_file():
            raise FileError(f"{path.name} is not a file.")
        data = path.read_bytes()
    except OSError as error:
        raise FileError(f"Could not open {path.name}: {error.strerror}") from error
    try:
        text = data.removeprefix(BOM).decode("utf-8")
    except UnicodeDecodeError as error:
        raise FileError(f"{path.name} is not a UTF-8 text file.") from error
    if "\0" in text:
        raise FileError(f"{path.name} is not a text file.")
    newline = "\r\n" if "\r\n" in text else "\n"
    return FileText(text.replace("\r\n", "\n"), newline, data.startswith(BOM), data)


def write(path: Path, text: str, newline: str = "\n", bom: bool = False) -> bytes:
    """Save through a temporary file, so a failure leaves the old file as it was."""
    try:
        data = (BOM if bom else b"") + text.replace("\n", newline).encode("utf-8")
    except UnicodeEncodeError as error:
        raise FileError(f"{path.name} has a broken character and cannot be saved.") from error
    target = QSaveFile(str(path))
    if not target.open(QIODevice.OpenModeFlag.WriteOnly):
        raise FileError(f"Could not save {path.name}: {target.errorString()}")
    if target.write(data) != len(data):
        target.cancelWriting()
    if not target.commit():
        raise FileError(f"Could not save {path.name}: {target.errorString()}")
    return data


def on_disk(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None
