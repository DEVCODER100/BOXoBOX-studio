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

The Studio does not contain RAMEN or BOXoBOX. It only runs their commands, so set those up first.

## What you need
- Linux Mint or another Ubuntu-based Linux (tested on Linux Mint with Python 3.12)
- **zig 0.17.1**, to build programs

## Set up

All three go next to each other in `~/Projects`.

### 1. System packages

```bash
sudo apt install git python3-venv libxcb-cursor0
```

### 2. RAMEN

```bash
mkdir -p ~/Projects && cd ~/Projects
git clone https://github.com/DEVCODER100/ramen-lang.git
python3 -m venv ramen-lang/.venv
ramen-lang/.venv/bin/pip install -e ramen-lang
```

### 3. BOXoBOX

```bash
cd ~/Projects
git clone https://github.com/DEVCODER100/BOXoBOX-compiler-for-RAMEN-.git BOXoBOX
python3 -m venv BOXoBOX/.venv
BOXoBOX/.venv/bin/pip install -e ramen-lang
BOXoBOX/.venv/bin/pip install -e BOXoBOX --no-deps
```

### 4. zig

Download zig 0.17.1 from [ziglang.org/download](https://ziglang.org/download/) and unpack it. Then
link the program into a folder on your PATH, using the folder you unpacked:

```bash
mkdir -p ~/.local/bin && ln -s /path/to/zig-folder/zig ~/.local/bin/zig
```

Log out and in again if `zig version` is not found.

### 5. BOXoBOX Studio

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

## Good to know
- A built program shows its output only when it ends.
- A built program runs only `main()`. Other top-level code is left out.

## License

MIT, Dev Gupta, 2026. See `LICENSE`. The fonts Figtree and JetBrains Mono have their own licence
(SIL Open Font License), in the files next to them.
