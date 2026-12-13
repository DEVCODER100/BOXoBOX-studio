#!/usr/bin/env bash
# For tests only, while there is no compiler release: pack/stand-in-compiler.sh FOLDER
# Writes an archive shaped like the release. Its boxobox only calls the one in
# ~/Projects/BOXoBOX on this machine, so it works nowhere else.
set -euo pipefail

name=boxobox-compiler-linux-x86_64
real="$HOME/Projects/BOXoBOX/.venv/bin/boxobox"
[ -x "$real" ] || { echo "there is no $real" >&2; exit 1; }
out="$(realpath "$1")"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
top="$work/$name"
mkdir -p "$top/app/_internal" "$top/app/licenses"
{
    echo '#!/usr/bin/env bash'
    printf 'exec %q "$@"\n' "$real"
} >"$top/app/boxobox"
chmod 755 "$top/app/boxobox"
echo "A stand-in for tests. Not the compiler." | tee "$top/app/STAND-IN" "$top/app/_internal/STAND-IN" "$top/app/licenses/STAND-IN" >"$top/LICENSE"
language="$("$real" --version | sed -n 's/.*RAMEN \([0-9.]*\).*/\1/p')"
echo "boxobox-compiler 0.0.0-stand-in, compiles RAMEN $language" >"$top/BOXOBOX_RELEASE"
tar -czf "$out/$name.tar.gz" -C "$work" "$name"
(cd "$out" && sha256sum "$name.tar.gz" >"$name.tar.gz.sha256")
