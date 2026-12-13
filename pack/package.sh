#!/usr/bin/env bash
# Makes the release: pack/package.sh PATH/boxobox-compiler-linux-x86_64.tar.gz
# The compiler archive needs its .sha256 file next to it.
# Result: dist/BOXoBOX-linux-x86_64.tar.gz and dist/BOXoBOX-linux-x86_64.tar.gz.sha256
set -euo pipefail

NAME=BOXoBOX-linux-x86_64
ZIG=zig-x86_64-linux-0.17.1.tar.xz
ZIG_URL="https://ziglang.org/download/0.17.1/$ZIG"
# From https://ziglang.org/download/index.json
ZIG_SHA256=3581863e3cbcfd0fce0efc682ce7e9e93da96668a977791d356a26d2a7e9b17a

die() {
    echo "package.sh: $*" >&2
    exit 1
}

[ $# -eq 1 ] && [ -f "$1" ] || die "give the compiler archive"
compiler="$(realpath "$1")"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
python="${PYTHON:-$root/.venv/bin/python}"
work="$root/build/package"

check() { # file, expected SHA256
    [ "$(sha256sum "$1" | awk '{ print $1 }')" = "$2" ] || die "wrong checksum: $1"
}

mkdir -p "$root/build/downloads"
zig="$root/build/downloads/$ZIG"
if [ ! -f "$zig" ]; then
    curl -fL --progress-bar -o "$zig.part" "$ZIG_URL"
    mv "$zig.part" "$zig"
fi
check "$zig" "$ZIG_SHA256"

rm -rf -- "$work"
mkdir -p "$work"
# First, so that a wrong archive stops this before the long part.
bash "$root/pack/add-compiler.sh" "$compiler" "$work/extra"
"$python" -m PyInstaller --noconfirm --clean --log-level WARN \
    --distpath "$work/pyinstaller" --workpath "$work/work" "$root/pack/boxobox-studio.spec"

app="$work/$NAME/app"
mkdir -p "$work/$NAME"
mv "$work/pyinstaller/app" "$app"

# zig and the compiler are copied as they are, after PyInstaller, so it changes nothing in them.
mkdir -p "$app/tools/zig" "$app/tools/compiler" "$app/licenses" "$app/share"
tar -xJf "$zig" -C "$app/tools/zig" --strip-components=1

cp -a "$work/extra/." "$app/"
"$app/tools/compiler/boxobox" --version || die "the compiler does not run from its new place"

"$python" -I "$root/pack/licences.py" "$app/licenses" "$work/pyinstaller/libraries.txt"
cp "$app/tools/zig/LICENSE" "$app/licenses/zig-LICENSE.txt"
cp "$root/src/studio/assets/logos/boxobox-icon.svg" "$app/share/boxobox-studio.svg"
cp "$root/uninstall.sh" "$app/uninstall.sh"
cp "$root/install.sh" "$root/uninstall.sh" "$work/$NAME/"
touch "$app/.boxobox-app"

# A stand-in compiler is for tests only. Its release gets another name.
file="$NAME.tar.gz"
if [ -f "$app/tools/compiler/STAND-IN" ]; then
    file="$NAME-STAND-IN.tar.gz"
    echo "This uses the stand-in compiler. Do not publish $file."
fi
mkdir -p "$root/dist"
tar -czf "$root/dist/$file" -C "$work" "$NAME"
(cd "$root/dist" && sha256sum "$file" >"$file.sha256")
ls -lh "$root/dist/$file"
