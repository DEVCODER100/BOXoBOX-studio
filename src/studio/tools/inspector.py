"""`ramen types`, then `ramen check --native`: what the right panel and the hover show."""

import json
from dataclasses import dataclass
from pathlib import Path

from .checker import Checker
from .runner import Result, Runner

NO_ANSWER = "ramen's answer could not be read."
ERRORS = "errors"  # why there are no facts: the file has errors


@dataclass(frozen=True)
class TypedFunction:
    """One fully typed function, as `ramen types` reports it."""

    name: str
    line: int
    variables: tuple  # of (name, type, line)
    expressions: tuple  # of (line, text, type)


@dataclass(frozen=True)
class Facts:
    typed: tuple  # of TypedFunction
    outline: tuple  # of (name, line or None): every function


def types_answer(text: str) -> tuple | str | None:
    """The typed functions, ERRORS, or None if the answer makes no sense."""
    try:
        answer = json.loads(text)
        if answer["ok"] is not True:
            return ERRORS if answer["errors"] else None
        return tuple(
            TypedFunction(
                str(f["function"]),
                int(f["line"]),
                tuple((str(v["name"]), str(v["type"]), int(v["line"])) for v in f["variables"]),
                tuple((int(e["line"]), str(e["text"]), str(e["type"])) for e in f["expressions"]),
            )
            for f in answer["functions"]
        )
    except (ValueError, RecursionError, KeyError, TypeError):
        return None


def native_answer(text: str) -> list | dict | None:
    """The list of functions, or the report of a file with errors, or None if unreadable."""
    try:
        answer = json.loads(text)
        if isinstance(answer, dict):
            errors = [e for e in answer["errors"] if isinstance(e, dict)]
            return {"errors": errors} if errors else None
        if all(isinstance(f["function"], str) and isinstance(f["reasons"], list)
               and isinstance(f["compilable"], bool) for f in answer):
            return answer
    except (ValueError, RecursionError, KeyError, TypeError):
        pass
    return None


def outline_of(native: list, typed: tuple) -> tuple:
    """Every function of the file; only the typed ones have a line."""
    lines = {f.name: f.line for f in typed}
    return tuple((f["function"], lines.get(f["function"])) for f in native)


class Inspector(Checker):
    """Like the checker, a new request cancels the one before it.

    `finished` gives the ticket, Facts or None, and why there are none.
    """

    def _start(self) -> None:
        program, path, ticket = self._next
        self._next = None
        self._ask(program, path, ["types", str(path), "--json"],
                  lambda result: self._typed(program, path, ticket, result))

    def _ask(self, program: Path, path: Path, args: list[str], then) -> None:
        runner = self.runner = Runner(self)
        runner.finished.connect(lambda result, r=runner: self._answered(r, then, result))
        runner.start(program, args, cwd=path.parent, report=False, hold_out=True, hold_err=True)

    def _answered(self, runner: Runner, then, result: Result) -> None:
        runner.deleteLater()
        if runner is not self.runner:
            return  # cancelled
        self.runner = None
        then(result)

    def _typed(self, program: Path, path: Path, ticket: object, result: Result) -> None:
        typed = types_answer(result.out)
        if result.start_error:
            self.finished.emit(ticket, None, f"Could not start ramen: {result.start_error}")
        elif not isinstance(typed, tuple):
            self.finished.emit(ticket, None, typed or NO_ANSWER)
        else:
            self._ask(program, path, ["check", "--native", str(path), "--json"],
                      lambda answer: self._listed(ticket, typed, answer))

    def _listed(self, ticket: object, typed: tuple, result: Result) -> None:
        native = native_answer(result.out)
        if isinstance(native, list):
            self.finished.emit(ticket, Facts(typed, outline_of(native, typed)), "")
        else:
            self.finished.emit(ticket, None, ERRORS if native else NO_ANSWER)
