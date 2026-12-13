# BOXoBOX Studio

A small desktop code editor for the **RAMEN** language and its compiler **BOXoBOX**.
You can edit `.rmn` files, run them, see errors, build a native program and search your folder.

![BOXoBOX Studio with a RAMEN program open and its output below](docs/screenshot.png)

The Studio is one of three projects:

| Project | What it is |
|---|---|
| [RAMEN](https://github.com/DEVCODER100/ramen-lang) | the language: `ramen run`, `ramen check` and more |
| [BOXoBOX](https://github.com/DEVCODER100/BOXoBOX-compiler-for-RAMEN-) | the compiler: turns a RAMEN program into a native program |
| BOXoBOX Studio | this editor |

## Download and install

For Linux on x86_64: Ubuntu 22.04, Linux Mint 21, or newer. You need no `sudo`, except when a
system package is missing: the installers then print the command.

### 1. The app

Download `BOXoBOX-linux-x86_64.tar.gz` from the
[releases page](https://github.com/DEVCODER100/BOXoBOX-studio/releases), then, in the folder where
you saved it:

```bash
tar -xzf BOXoBOX-linux-x86_64.tar.gz
```
```bash
cd BOXoBOX-linux-x86_64
```
```bash
./install.sh
```

The compiler and zig are inside. Open **BOXoBOX** from your app menu, or run `boxobox-studio`.

### 2. The RAMEN language

Download `ramen-linux.tar.gz` from the
[RAMEN releases page](https://github.com/DEVCODER100/ramen-lang/releases), then:

```bash
tar -xzf ramen-linux.tar.gz
```
```bash
cd ramen-linux
```
```bash
./install.sh
```

RAMEN needs Python 3.10 or newer. In the app, press **Check again** (or start the app again).

### 3. A first program

Choose File > New, type this and save it as `hello.rmn`:

```text
fn main() -> None:
    print("Hello from RAMEN")

main()
```

Press **Run**. Then press `Ctrl+Shift+B`: the app builds a native program in `build/` next to your
file. The line `main()` is for Run; a built program starts at `fn main` by itself.

### Remove the app

```bash
bash ~/.local/share/boxobox/uninstall.sh
```

Your programs and settings stay.

### From a git clone

`git clone` gives only the source code, so `./install.sh` in a clone downloads the latest release,
checks its SHA256 and installs it:

```bash
git clone https://github.com/DEVCODER100/BOXoBOX-studio.git
```
```bash
cd BOXoBOX-studio
```
```bash
./install.sh
```

## Run from the source code

The rest of this page is for working on the app itself. It then runs RAMEN and BOXoBOX from their
own folders in `~/Projects`.

### What you need
- Linux Mint or another Ubuntu-based Linux (tested on Linux Mint with Python 3.12)
- **zig 0.17.1**, to build programs

### Set up

All three go next to each other in `~/Projects`.

#### 1. System packages

```bash
sudo apt install git python3-venv libxcb-cursor0
```

#### 2. RAMEN

```bash
mkdir -p ~/Projects && cd ~/Projects
git clone https://github.com/DEVCODER100/ramen-lang.git
python3 -m venv ramen-lang/.venv
ramen-lang/.venv/bin/pip install -e ramen-lang
```

#### 3. BOXoBOX

```bash
cd ~/Projects
git clone https://github.com/DEVCODER100/BOXoBOX-compiler-for-RAMEN-.git BOXoBOX
python3 -m venv BOXoBOX/.venv
BOXoBOX/.venv/bin/pip install -e ramen-lang
BOXoBOX/.venv/bin/pip install -e BOXoBOX --no-deps
```

#### 4. zig

Download zig 0.17.1 from [ziglang.org/download](https://ziglang.org/download/) and unpack it. Then
link the program into a folder on your PATH, using the folder you unpacked:

```bash
mkdir -p ~/.local/bin && ln -s /path/to/zig-folder/zig ~/.local/bin/zig
```

Log out and in again if `zig version` is not found.

#### 5. BOXoBOX Studio

```bash
git clone https://github.com/DEVCODER100/BOXoBOX-studio.git ~/Projects/boxobox-studio
cd ~/Projects/boxobox-studio
python3 -m venv .venv
.venv/bin/pip install -e .
```

The Studio looks for the tools in this order:

1. a path you chose: `⋯` > About BOXoBOX > Tool paths
2. for `boxobox` the copy inside the packed app; for `ramen` `~/.local/bin/ramen`, then your `PATH`
3. `~/Projects/ramen-lang/.venv/bin/ramen` and `~/Projects/BOXoBOX/.venv/bin/boxobox`

## Run
    cd ~/Projects/boxobox-studio
    .venv/bin/boxobox-studio

## Tests
They use the real `ramen` and `boxobox`. Run them one file at a time:

    .venv/bin/pip install -e '.[dev]'
    for f in tests/test_*.py; do .venv/bin/pytest -q "$f"; done

## Make a release

The GitHub workflow `release.yml` builds the app on every pull request and tag. For a release: set the
version in `pyproject.toml` and `src/studio/__init__.py`, merge, push the tag `vX.Y.Z`, then press
**Publish release** on the draft that GitHub makes.

## Good to know
- A built program shows its output only when it ends.
- A built program runs only `main()`. Other top-level code is left out.

## License

MIT, Dev Gupta, 2026. See `LICENSE`. The download also holds zig, Qt and PySide6 (LGPL), the compiler
and other parts with their own licences: see the `licenses/` folders in it. The fonts Figtree and JetBrains Mono have their own licence
(SIL Open Font License), in the files next to them.
