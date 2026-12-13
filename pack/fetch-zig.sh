#!/usr/bin/env bash
# Downloads zig into build/downloads/, once, checks it, and prints the path of the archive.
set -euo pipefail

ZIG=zig-x86_64-linux-0.17.1.tar.xz
ZIG_URL="https://ziglang.org/download/0.17.1/$ZIG"
# From https://ziglang.org/download/index.json
ZIG_SHA256=3581863e3cbcfd0fce0efc682ce7e9e93da96668a977791d356a26d2a7e9b17a

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
zig="$root/build/downloads/$ZIG"
mkdir -p "$root/build/downloads"
if [ ! -f "$zig" ]; then
    curl -fsSL -o "$zig.part" "$ZIG_URL"
    mv "$zig.part" "$zig"
fi
if [ "$(sha256sum "$zig" | awk '{ print $1 }')" != "$ZIG_SHA256" ]; then
    echo "fetch-zig.sh: wrong checksum: $zig" >&2
    exit 1
fi
echo "$zig"
