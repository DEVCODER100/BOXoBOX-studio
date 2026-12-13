#!/usr/bin/env bash
# Removes what install.sh made. Your settings and your programs are kept.
set -euo pipefail

MARK="# Written by the BOXoBOX Studio installer. uninstall.sh removes only a file with this line."

main() {
    [ -n "${HOME:-}" ] || {
        echo "uninstall.sh: HOME is not set." >&2
        exit 1
    }
    local bin="$HOME/.local/bin" menu="${XDG_DATA_HOME:-$HOME/.local/share}"
    local target="$HOME/.local/share/boxobox"

    local command="$bin/boxobox-studio"
    if [ -L "$command" ] && [ "$(readlink "$command")" = "$target/boxobox-studio" ]; then
        rm -f -- "$command"
    fi
    if [ -f "$bin/boxobox" ] && [ ! -L "$bin/boxobox" ] && grep -qxF "$MARK" "$bin/boxobox"; then
        rm -f -- "$bin/boxobox"
    fi

    rm -f -- "$menu/applications/boxobox-studio.desktop" \
        "$menu/mime/packages/boxobox-studio.xml" \
        "$menu/icons/hicolor/scalable/apps/boxobox-studio.svg"
    local defaults="${XDG_CONFIG_HOME:-$HOME/.config}/mimeapps.list"
    if [ -f "$defaults" ]; then
        sed -i '/^text\/x-ramen=boxobox-studio\.desktop;\{0,1\}$/d' "$defaults"
    fi
    if command -v update-mime-database >/dev/null && [ -d "$menu/mime" ]; then
        update-mime-database "$menu/mime" >/dev/null 2>&1 || true
    fi
    if command -v update-desktop-database >/dev/null && [ -d "$menu/applications" ]; then
        update-desktop-database "$menu/applications" >/dev/null 2>&1 || true
    fi

    if [ -f "$target/.boxobox-app" ]; then
        rm -rf -- "$target"
    elif [ -e "$target" ]; then
        echo "Not removed, because install.sh did not make it: $target"
    fi
    echo "BOXoBOX Studio is removed. Your settings in ~/.config/boxobox-studio are kept."
}

# In one line: this file may be inside the folder it removes.
main "$@"; exit
