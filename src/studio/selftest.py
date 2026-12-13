"""`--self-test FILE`: build and run a program with the tools the app would use, without a window.

The packaging tests use it to check the packed app.
"""

import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QEventLoop

from .tools.config import Tools
from .tools.runner import Runner


def _run(program: Path, args: list[str], cwd: Path) -> bool:
    """Run one program, print what it says, and tell whether it succeeded."""
    runner, loop, results = Runner(), QEventLoop(), []
    runner.output.connect(lambda text: print(text, end="", flush=True))
    runner.finished.connect(lambda result: (results.append(result), loop.quit()))
    print(f"$ {program} {' '.join(args)}", flush=True)
    runner.start(program, args, cwd=cwd, report=False)
    if not results:  # a program that cannot start has already finished
        loop.exec()
    result = results[0]
    if result.start_error:
        print(f"Could not start {program}: {result.start_error}", file=sys.stderr)
    return not result.start_error and not result.crashed and result.exit_code == 0


def self_test(source: Path) -> int:
    tools = Tools()
    source = source.absolute()
    folder = source.parent
    if not tools.problem("ramen") and not _run(tools.path("ramen"), ["run", str(source)], folder):
        return 1
    if problem := tools.problem("boxobox"):
        print(problem, file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as temporary:
        out = Path(temporary) / source.stem
        built = _run(tools.path("boxobox"), ["build", str(source), "-o", str(out)], folder)
        return 0 if built and _run(out, [], folder) else 1
