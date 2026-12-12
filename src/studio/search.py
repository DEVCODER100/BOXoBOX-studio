"""Search the text of every file in a folder, a few files at a time."""

import os
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

SKIP_FOLDERS = {".git", ".venv", "build"}
MAX_BYTES = 1_000_000  # larger files are skipped
MAX_MATCHES = 1000
SNIPPET = 200


@dataclass(frozen=True)
class Match:
    path: Path
    line: int  # from 1
    column: int  # from 1, in characters
    length: int
    snippet: str


def pattern_for(query: str, match_case: bool) -> re.Pattern:
    """The query as plain text."""
    return re.compile(re.escape(query), 0 if match_case else re.IGNORECASE)


def read_text(path: Path) -> str | None:
    """The text of a file, or None when it is not one to search."""
    try:
        if not path.is_file() or path.stat().st_size > MAX_BYTES:
            return None
        data = path.read_bytes()
        if b"\0" in data:
            return None
        return data.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return None


def matches_in(path: Path, text: str, pattern: re.Pattern) -> Iterator[Match]:
    """One match for each line that has the text."""
    for number, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        if found := pattern.search(line):
            start = max(found.start() - SNIPPET // 2, 0)
            snippet = line[start:start + SNIPPET].strip()
            yield Match(path, number, found.start() + 1, len(found[0]), snippet)


def walk(folder: Path, pattern: re.Pattern, unsaved: dict[Path, str]) -> Iterator[list[Match]]:
    """The matches of one file after another. `unsaved` is the text of files being edited."""
    for root, folders, names in os.walk(folder):
        folders[:] = sorted(f for f in folders if f not in SKIP_FOLDERS)
        for name in sorted(names):
            path = Path(root, name)
            text = unsaved.get(path.resolve()) if unsaved else None
            if text is None:
                text = read_text(path)
            yield [] if text is None else list(matches_in(path, text, pattern))
