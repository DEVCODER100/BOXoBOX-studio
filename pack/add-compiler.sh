#!/usr/bin/env bash
# Puts the compiler release into a folder: add-compiler.sh ARCHIVE APP_FOLDER
# ARCHIVE is boxobox-compiler-linux-x86_64.tar.gz, with its .sha256 file next to it:
#   boxobox-compiler-linux-x86_64/  app/  BOXOBOX_RELEASE  LICENSE  ...
# The whole app/ folder goes to APP_FOLDER/tools/compiler/.
set -euo pipefail

NAME=boxobox-compiler-linux-x86_64

die() {
    echo "add-compiler.sh: $*" >&2
    exit 1
}

[ $# -eq 2 ] && [ -f "$1" ] || die "give the compiler archive and the app folder"
archive="$1" app="$2"
[ -f "$archive.sha256" ] || die "there is no $archive.sha256"
wanted="$(awk 'NR == 1 { print $1 }' "$archive.sha256")"
[ "$(sha256sum "$archive" | awk '{ print $1 }')" = "$wanted" ] || die "wrong checksum: $archive"

work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
tar -xzf "$archive" -C "$work"
top="$work/$NAME"
[ -x "$top/app/boxobox" ] || die "there is no program $NAME/app/boxobox in the archive"
[ -f "$top/BOXOBOX_RELEASE" ] || die "there is no $NAME/BOXOBOX_RELEASE in the archive"
[ -f "$top/LICENSE" ] || die "there is no $NAME/LICENSE in the archive"
[ -d "$top/app/licenses" ] || die "there are no licence notices in $NAME/app/licenses"

mkdir -p "$app/tools/compiler" "$app/licenses"
cp -a "$top/app/." "$app/tools/compiler/"
cp "$top/BOXOBOX_RELEASE" "$app/tools/compiler/" # for the About box
cp "$top/LICENSE" "$app/licenses/compiler-LICENSE.txt"
