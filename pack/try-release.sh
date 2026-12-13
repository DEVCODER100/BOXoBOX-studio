#!/usr/bin/env bash
# Tries a packed app the way a user would: pack/try-release.sh APP.tar.gz RAMEN.tar.gz
# Installs it into an empty HOME, with no zig on PATH, first without RAMEN and then with it.
set -euo pipefail

NAME=BOXoBOX-linux-x86_64

die() {
    echo "try-release.sh: $*" >&2
    exit 1
}

[ $# -eq 2 ] && [ -f "$1" ] && [ -f "$2" ] || die "give the app archive and the RAMEN archive"
app_archive="$(realpath "$1")" ramen_archive="$(realpath "$2")"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/home" "$work/app" "$work/ramen"
(cd "$(dirname "$app_archive")" && sha256sum -c "$(basename "$app_archive").sha256")
tar -xzf "$app_archive" -C "$work/app"
tar -xzf "$ramen_archive" -C "$work/ramen"

in_home() { env -i HOME="$work/home" PATH=/usr/bin:/bin LANG=C.UTF-8 "$@"; }
step() { printf '\n== %s\n' "$*"; }
app="$work/home/.local/bin/boxobox-studio"
program="$work/hello.rmn"
printf 'fn main() -> None:\n    print("it works")\n\nmain()\n' >"$program"

start_window() { # it must still be running after 10 seconds
    local code=0
    in_home env QT_QPA_PLATFORM=offscreen timeout 10 "$app" "$program" || code=$?
    [ "$code" = 124 ] || die "the app ended by itself, with code $code"
}

times_it_works() { # build (and with RAMEN also run) the program; how often it printed
    local output
    output="$(in_home "$app" --self-test "$program")" || die "the self-test failed: $output"
    echo "$output" >&2
    grep -cx "it works" <<<"$output"
}

step "Install the app"
in_home bash "$work/app/$NAME/install.sh"
step "Start it without RAMEN"
in_home "$app" --version
start_window
step "Build with the bundled compiler and zig"
[ "$(times_it_works)" = 1 ] || die "the built program did not print its line"
step "Install RAMEN from its release"
in_home bash "$work/ramen/ramen-linux/install.sh"
step "Run and build"
[ "$(times_it_works)" = 2 ] || die "ramen run and the built program should both print the line"
start_window
step "Uninstall"
in_home bash "$work/home/.local/share/boxobox/uninstall.sh"
[ ! -e "$work/home/.local/share/boxobox" ] && [ ! -e "$app" ] && [ ! -L "$app" ] ||
    die "something of the app is left"
printf '\nAll steps passed.\n'
