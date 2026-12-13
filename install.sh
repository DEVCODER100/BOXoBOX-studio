#!/usr/bin/env bash
# Installs BOXoBOX Studio for this user. It needs no sudo.
#
# In an extracted release it installs the app/ folder next to this script.
# In a git clone it first downloads the latest release and checks its SHA256.
set -euo pipefail

NAME=BOXoBOX-linux-x86_64
RELEASES="${BOXOBOX_RELEASE_URL:-https://github.com/DEVCODER100/BOXoBOX-studio/releases/latest/download}"
MARK="# Written by the BOXoBOX Studio installer. uninstall.sh removes only a file with this line."

work="" new="" old="" target=""

die() {
    echo "install.sh: $*" >&2
    exit 1
}

cleanup() {
    if [ -n "$new" ]; then rm -rf -- "$new"; fi
    if [ -n "$old" ]; then
        # A half-done upgrade: put the version that was there back.
        if [ -d "$old/app" ] && [ ! -e "$target" ]; then mv -- "$old/app" "$target"; fi
        rm -rf -- "$old"
    fi
    if [ -n "$work" ]; then rm -rf -- "$work"; fi
}

download_and_install() {
    command -v curl >/dev/null || die "curl is needed for the download: sudo apt install curl"
    work="$(mktemp -d)"
    local file="$NAME.tar.gz" wanted got
    echo "Downloading $file from the latest release..."
    curl -fL --progress-bar -o "$work/$file" "$RELEASES/$file" ||
        die "the download failed. Is there a release at $RELEASES ?"
    curl -fsSL -o "$work/$file.sha256" "$RELEASES/$file.sha256" || die "no checksum file to download."
    wanted="$(awk 'NR == 1 { print $1 }' "$work/$file.sha256")"
    got="$(sha256sum "$work/$file" | awk '{ print $1 }')"
    [ "$wanted" = "$got" ] || die "the download does not match its checksum. Nothing was installed."
    mkdir "$work/unpacked"
    tar -xzf "$work/$file" -C "$work/unpacked"
    bash "$work/unpacked/$NAME/install.sh"
}

refresh_menus() {
    local menu="$1"
    if command -v update-mime-database >/dev/null; then
        update-mime-database "$menu/mime" >/dev/null 2>&1 || true
    fi
    if command -v update-desktop-database >/dev/null; then
        update-desktop-database "$menu/applications" >/dev/null 2>&1 || true
    fi
}

install_app() {
    local source="$1" bin="$HOME/.local/bin" menu="${XDG_DATA_HOME:-$HOME/.local/share}"
    local data="$HOME/.local/share"
    target="$data/boxobox"
    if [ -e "$target" ] && [ ! -f "$target/.boxobox-app" ]; then
        die "$target exists and was not made by this installer. Move it away and run this again."
    fi

    echo "Copying the app to $target ..."
    mkdir -p "$data" "$bin"
    new="$(mktemp -d "$data/boxobox.new.XXXXXX")"
    cp -a "$source/." "$new/"
    chmod 755 "$new"
    touch "$new/.boxobox-app"
    if [ -e "$target" ]; then
        old="$(mktemp -d "$data/boxobox.old.XXXXXX")"
        mv -- "$target" "$old/app"
    fi
    mv -- "$new" "$target"
    new=""

    # The command of the app
    local command="$bin/boxobox-studio"
    if [ -L "$command" ] && [ "$(readlink "$command")" = "$target/boxobox-studio" ]; then
        :
    elif [ -e "$command" ] || [ -L "$command" ]; then
        echo "Not replaced, because this installer did not make it: $command"
    else
        ln -s "$target/boxobox-studio" "$command"
    fi

    # The command of the compiler, only if there is none: `ramen build` calls it.
    # The compiler's own installer makes it a link to its program. Never write through a link:
    # that would overwrite the program. A dead link left by that installer is removed.
    if [ -L "$bin/boxobox" ] && [ ! -e "$bin/boxobox" ] &&
        [ "$(readlink "$bin/boxobox")" = "$data/boxobox-compiler/app/boxobox" ]; then
        rm -f -- "$bin/boxobox"
    fi
    if [ ! -e "$bin/boxobox" ] && [ ! -L "$bin/boxobox" ]; then
        {
            echo '#!/usr/bin/env bash'
            echo "$MARK"
            printf 'export RAMEN_ZIG=%q\n' "$target/tools/zig/zig"
            printf 'exec %q "$@"\n' "$target/tools/compiler/boxobox"
        } >"$bin/boxobox"
        chmod 755 "$bin/boxobox"
    elif ! grep -qxF "$MARK" "$bin/boxobox" 2>/dev/null; then
        echo "Kept your own $bin/boxobox."
    fi

    # Menu entry, icon and the .rmn file type
    mkdir -p "$menu/applications" "$menu/mime/packages" "$menu/icons/hicolor/scalable/apps"
    cp -- "$target/share/boxobox-studio.svg" "$menu/icons/hicolor/scalable/apps/"
    cat >"$menu/applications/boxobox-studio.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=BOXoBOX
GenericName=Code Editor
Comment=Write, run and build RAMEN programs
Exec="$target/boxobox-studio" %F
TryExec=$target/boxobox-studio
Icon=boxobox-studio
Terminal=false
Categories=Development;IDE;
MimeType=text/x-ramen;
StartupWMClass=boxobox-studio
DESKTOP
    cat >"$menu/mime/packages/boxobox-studio.xml" <<'MIME'
<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="text/x-ramen">
    <comment>RAMEN program</comment>
    <sub-class-of type="text/plain"/>
    <glob pattern="*.rmn"/>
  </mime-type>
</mime-info>
MIME
    refresh_menus "$menu"
    if command -v xdg-mime >/dev/null; then
        xdg-mime default boxobox-studio.desktop text/x-ramen >/dev/null 2>&1 || true
    fi

    echo
    echo "Installed. Open BOXoBOX from the app menu, or run: boxobox-studio"
    echo "To remove it: bash $target/uninstall.sh"
    case ":$PATH:" in
    *":$bin:"*) ;;
    *) echo "Note: $bin is not on your PATH yet. Log out and in again." ;;
    esac

    local libraries
    libraries="$(PATH="$PATH:/usr/sbin:/sbin" ldconfig -p 2>/dev/null || true)"
    if [ -n "$libraries" ] && ! grep -q 'libxcb-cursor\.so\.0' <<<"$libraries"; then
        echo
        echo "One system library is missing, and the app will not start without it. Run:"
        echo "    sudo apt install libxcb-cursor0"
    fi
}

main() {
    local here
    here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    [ "$(uname -sm)" = "Linux x86_64" ] || die "BOXoBOX needs Linux on x86_64."
    [ -n "${HOME:-}" ] || die "HOME is not set."
    trap cleanup EXIT
    if [ -x "$here/app/boxobox-studio" ]; then
        install_app "$here/app"
    elif [ -f "$here/pyproject.toml" ]; then
        download_and_install
    else
        die "there is no app folder next to this script."
    fi
}

main "$@"
