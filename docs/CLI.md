# The command-line tools, as they really behave

Checked on 2026-12-12 by running them: RAMEN 0.8.0, BOXoBOX 0.1.0, zig 0.17.1, Python 3.12.3.
The app uses the tools **only** as subprocesses. In the samples, `/…/` stands for a shortened folder path.

## Where the programs are

| Program | Path | Note |
|---|---|---|
| ramen | `~/Projects/ramen-lang/.venv/bin/ramen` | works |
| boxobox | `~/Projects/ramen-lang/.venv/bin/boxobox` | works |
| boxobox | `~/Projects/BOXoBOX/.venv/bin/boxobox` | works (the app's default); installed after Part 0, see `DECISIONS.md` |

Both `.venv` folders use the same `ramen-lang` 0.8.0, installed from the same checkout.

## Commands

| Command | JSON with `--json` | Exit code |
|---|---|---|
| `ramen run file.rmn [-- args]` (`--tree`, `--ir`) | report as the **last** stdout line | 0 ok, 1 error, N after `os.exit(N)` |
| `ramen check file.rmn` | one object | 0 ok, 1 errors |
| `ramen check --native file.rmn` | a **list** (an object if the file has errors) | 0 even if nothing is compilable; 1 if errors |
| `ramen types file.rmn` | one object | 0 / 1 |
| `ramen ir file.rmn [--verify]` | one object on success; **no JSON on errors** (text on stderr) | 0 / 1 / 2 internal |
| `ramen build` / `boxobox build file.rmn [-o out] [--emit-c] [--run] [--target linux\|windows] [--memory-limit MB]` | none (`--json` is ignored) | 0 / 1; with `--run` the program's code; a bad flag or value prints `UsageError` and exits 1; `boxobox` with no known command exits 2 |
| `ramen fmt [--check] files/folders` | none | 0 / 1 |
| `ramen test [folder]` | none | 0 / 1 |
| `ramen` or `ramen repl` | none | interactive prompt |
| `ramen --version` | prints `RAMEN 0.8.0` | 0 |
| `boxobox --version` | prints `BOXoBOX (compiles RAMEN 0.8.0)` (**not** 0.1.0) | 0 |

`ramen --help` and `boxobox --help` work. There is **no** `ramen <command> --help`: `ramen run --help` says it
cannot read a file named `--help`, and `ramen test --help` / `ramen fmt --help` really run tests / format.

Flags may be anywhere on the line. Everything after `--` goes to the program, so the app must put program
arguments after `--`.

## JSON samples

`check` (all errors of one kind, at most 20):

```json
{"ok": false, "file": "typeerr.rmn", "errors": [{"type": "TypeError", "line": 2, "column": 5,
 "message": "this function must return str, not int",
 "fix": "Return a value of that type, or change the type after '->'.",
 "file": "/…/typeerr.rmn", "trace": [], "function": "<program>"}]}
```

`run`, success (the program printed `255` first):

```json
{"ok": true, "file": "ok.rmn", "errors": []}
```

`run`, runtime error inside a function (only the first error):

```json
{"ok": false, "file": "runtime.rmn", "errors": [{"type": "RuntimeError", "line": 2, "column": 14,
 "message": "index 5 is out of range (length is 2)", "fix": "Use an index from 0 to the length minus one.",
 "file": "/…/runtime.rmn",
 "trace": [{"file": "/…/runtime.rmn", "line": 8, "function": "<program>"},
           {"file": "/…/runtime.rmn", "line": 6, "function": "main"}], "function": "get"}]}
```

`run`, after `os.exit(3)`: `{"ok": false, "file": "exitcode.rmn", "errors": []}` (not ok, but no errors).

Missing file: `"type": "FileError"`, with `line`, `column` and `file` all `null`.

`check --native`:

```json
[{"function": "count", "compilable": false, "reasons": [{"line": 2, "column": 13, "message": "dicts are not supported yet"}]},
 {"function": "main", "compilable": false, "reasons": [{"line": 6, "column": 11, "message": "calls `count`, which is not compilable"}]}]
```

`types`:

```json
{"ok": true, "file": "ok.rmn", "functions": [{"function": "total", "line": 2,
 "parameters": [{"name": "numbers", "type": "list[int]"}], "return_type": "int",
 "variables": [{"name": "numbers", "line": 2, "type": "list[int]", "kind": "param"},
               {"name": "result", "line": 3, "type": "int", "kind": "let mut"},
               {"name": "n", "line": 4, "type": "int", "kind": "for"}],
 "expressions": [{"line": 5, "text": "result + n", "type": "int"}]}]}
```

`ir`: `{"functions": [{"name", "params", "returns", "locals", "blocks"}]}`; "not lowered" notes go to stderr.

## Text output

Errors without `--json`, and **all** `build` errors, are text on stderr:

```text
RuntimeError: index 5 is out of range (length is 2)
  --> runtime.rmn, line 2, column 14 (in get)
        return xs[i]
                 ^
Fix: Use an index from 0 to the length minus one.
```

A compiled program prints exactly the same. A build that cannot compile says, for example,
``BuildError: cannot build: there is no `fn main() -> None:` `` (only the first problem).

## Things the app must handle

1. **Columns count characters; Qt counts UTF-16 units.** An emoji is 1 for RAMEN and 2 for Qt. Convert.
2. **`ramen run` output is held back when piped.** Set `PYTHONUNBUFFERED=1` to see it live.
3. **A compiled program holds its output when piped** (64 KB buffer; line by line only in a real terminal).
   Stopping it loses the unshown output. This cannot be fixed with a flag. A possible way is to run the built
   program in a pseudo-terminal (Linux `pty`; Windows needs another way). Decided in Part 5: not for now.
4. **Killing `boxobox build --run` leaves the compiled program running.** Kill the whole process group, or
   build first and then start the program directly.
5. **`boxobox build` needs the output folder to exist**, or it crashes with a Python traceback. Create `build/` first.
6. `--emit-c` puts the C file next to the program: `-o build/x` gives `build/x.c`; `-o build/x.exe` gives `build/x.c`.
7. Run programs with the file's folder as the working directory (`io.read_file` uses it).
8. An error can be in an imported file: use each error's own `file`.
9. Give `ramen` UTF-8 files. BOM and CRLF are fine.
10. At the end of input, `input()` is a runtime error. The input box needs a way to send "end of input".
11. `ramen fmt` leaves a file with syntax errors unchanged and still says `0 problem(s)`, exit 0. Run `check` first.
12. `ramen test` looks for `test_*.rmn` in the given folder (default: the current folder), so set the folder.
13. `check` does not report errors inside imported files (seen in Part 4); `run` does.

14. `ramen run` runs the top-level code only: it does **not** call `main` by itself. A compiled program runs
    `main` only and **leaves out** other top-level statements (seen in Part 5, no warning). So a program prints
    the same both ways when its only top-level statement is `main()`.
15. `boxobox build` succeeds when `main` compiles, even if functions that `main` does not use cannot.

16. `ramen test <folder>` also runs the `test_*.rmn` files of subfolders. It runs each file's top-level code
    (a `fn test_…` that is not called does nothing) and ends with `N passed, M failed`; exit 1 if any failed.
17. `ramen repl` is left with `exit` (not `exit()`). It works with piped input.

## Different from the first description

- `--help` does not exist per command.
- `check --native` JSON does **not** say whether there is a compilable `main` (only the text output does), and
  gives **no line number for a function** (only for the reasons it is not compilable).
- `types` lists only fully typed functions. Top-level variables never appear. Function lines are given here.
- `types` has no "frozen" field. `kind` is `param`, `let`, `let mut`, `for`, …; by the language rules a
  list or dict made with `let` is frozen.
- There are no warnings, only errors.
- `ir --json` gives no JSON when the file has errors.
- `build` has no JSON output.
- `input()` cannot be compiled: programs that read input run with `ramen run` only.
- A compiled program needs `fn main() -> None:`; top-level code like the design sample cannot be built.
- BOXoBOX has no `GUIDE.md`, and no `boxobox run` command.
- The VS Code grammar (`ramen-lang/vscode-ramen/syntaxes/ramen.tmLanguage.json`) is out of date: **no comments**,
  and no `elif class match case try except raise assert break continue pass True False None and or not`.
  The real word list is `KEYWORDS` in `ramen-lang/lexer.py`.

## System

- PySide6-Essentials is installed in the app's own `.venv` (6.12.1 at the audit).
- `libxcb-cursor0` (Qt 6 needs it on Mint) is installed: 0.1.4-1build1.
