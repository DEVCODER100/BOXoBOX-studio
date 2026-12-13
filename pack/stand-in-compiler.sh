#!/usr/bin/env bash
# For tests only, while there is no compiler release: pack/stand-in-compiler.sh FOLDER
# Writes an archive shaped like the release. Its boxobox only calls the one in
# ~/Projects/BOXoBOX on this machine, so it works nowhere else.
set -euo pipefail

real="$HOME/Projects/BOXoBOX/.venv/bin/boxobox"
[ -x "$real" ] || { echo "there is no $real" >&2; exit 1; }
out="$(realpath "$1")"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/app"
{
    echo '#!/usr/bin/env bash'
    printf 'exec %q "$@"\n' "$real"
} >"$work/app/boxobox"
chmod 755 "$work/app/boxobox"
echo "A stand-in for tests. Not the compiler." | tee "$work/app/STAND-IN" >"$work/LICENSE"
file=boxobox-compiler-linux-x86_64.tar.gz
tar -czf "$out/$file" -C "$work" app LICENSE
(cd "$out" && sha256sum "$file" >"$file.sha256")
