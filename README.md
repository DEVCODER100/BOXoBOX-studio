# BOXoBOX Studio

A small desktop code editor for the **RAMEN** language and its compiler **BOXoBOX**.
You can edit `.rmn` files, run them, see errors, build a native program and search your folder.

## What you need
- Linux Mint (tested with Python 3.12)
- **ramen-lang** and **BOXoBOX**, each with its own `.venv`, in `~/Projects`
- **zig**, to build programs (tested with 0.17.1)

The app does not contain RAMEN or BOXoBOX. It only runs their commands:

    ~/Projects/ramen-lang/.venv/bin/ramen
    ~/Projects/BOXoBOX/.venv/bin/boxobox

If the `boxobox` command is missing:

    ~/Projects/BOXoBOX/.venv/bin/python -m pip install -e ~/Projects/BOXoBOX --no-deps

Are your tools somewhere else? Open `⋯` > About BOXoBOX > Tool paths.

## Install
    sudo apt install git python3-venv libxcb-cursor0
    git clone https://github.com/DEVCODER100/BOXoBOX-studio.git ~/Projects/boxobox-studio
    cd ~/Projects/boxobox-studio
    python3 -m venv .venv
    .venv/bin/pip install -e .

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
