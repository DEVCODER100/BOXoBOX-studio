import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest

from studio import theme
from studio.app import setup_app
from studio.main_window import MainWindow


# The small RAMEN programs that the tests run, check and build.
PROGRAMS = {
    "compiled.rmn": """\
fn total(numbers: list[int]) -> int:
    let mut result = 0
    for n in numbers:
        result = result + n
    return result

fn main() -> None:
    print(total([100, 150, 5]))
    print("héllo 🍜")

main()
""",
    "compiled_endless.rmn": """\
fn main() -> None:
    print("start")
    while True:
        pass

main()
""",
    "compiled_error.rmn": """\
fn get(xs: list[int], i: int) -> int:
    return xs[i]

fn main() -> None:
    print("before")
    print(get([1, 2], 5))

main()
""",
    "endless.rmn": """\
let mut i = 0
print("start")
while True:
    i = i + 1
""",
    "endless_output.rmn": """\
while True:
    print("spam spam spam")
""",
    "hello.rmn": """\
print("hello")
print("héllo 🍜")
""",
    "helper_get.rmn": """\
fn get(xs: list[int]) -> int:
    return xs[5]

print(get([1, 2]))
""",
    "huge.rmn": """\
for i in range(200000):
    print(i)
print("done")
""",
    "input.rmn": """\
let name = input("Name? ")
print("Hi " + name)
""",
    "not_compilable.rmn": """\
fn count() -> None:
    let d = {"a": 1}
    print(d)

fn main() -> None:
    count()

main()
""",
    "runtime_error.rmn": """\
fn get(xs: list[int], i: int) -> int:
    return xs[i]

print("before")
print(get([1, 2], 5))
""",
    "shapes.rmn": """\
# Typed and untyped functions, for the right panel.

fn total(numbers: list[int]) -> int:
    let mut result = 0
    for n in numbers:
        result = result + n
    return result

fn greet(name):
    print("hello " + name)

fn main() -> None:
    let title = "🍜 sum"  # title and total
    let scores = [72, 88, 95]
    print(title, total( scores ))

main()
""",
    "syntax_error.rmn": """\
print("before")
if True
    print("x")
""",
    "type_errors.rmn": """\
fn f() -> str:
    return 1

fn main() -> None:
    let name = "x"
    name = "y"
    print("😀é", missing)
""",
    "uses_helper.rmn": """\
import helper_get
""",
}


@pytest.fixture(scope="session")
def examples(tmp_path_factory):
    """A folder of its own with the PROGRAMS as files."""
    folder = tmp_path_factory.mktemp("examples")
    for name, text in PROGRAMS.items():
        (folder / name).write_bytes(text.encode("utf-8"))
    return folder


@pytest.fixture(scope="session", autouse=True)
def styled_app(qapp):
    setup_app(qapp)
    return qapp


@pytest.fixture
def window(qtbot):
    result = MainWindow()
    qtbot.addWidget(result)
    result.resize(theme.WINDOW_WIDTH, theme.WINDOW_HEIGHT)
    result.show()
    result.activateWindow()
    qtbot.waitActive(result)
    return result


@pytest.fixture
def make_window(qtbot):
    """Windows whose questions to the user are answered by the test."""
    def make(settings=None):
        result = MainWindow(settings)
        result.asked, result.answer, result.errors = [], "discard", []
        result.ask_unsaved = lambda name: result.asked.append(name) or result.answer
        result.confirm_overwrite = lambda path: False
        result.confirm_large = lambda path, size: False
        result.ask_save_path = lambda editor: None
        result.show_error = result.errors.append
        qtbot.addWidget(result, before_close_func=lambda w: setattr(w, "answer", "discard"))
        result.resize(theme.WINDOW_WIDTH, theme.WINDOW_HEIGHT)
        result.show()
        result.activateWindow()
        qtbot.waitUntil(result.isActiveWindow)  # or shortcuts are not delivered
        return result

    return make
