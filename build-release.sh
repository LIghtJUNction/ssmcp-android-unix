#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cd "$root"
ndk=${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-${ANDROID_NDK:-}}}
: "${ndk:?Set ANDROID_NDK_HOME to the Android NDK}"
toolchain=("$ndk"/toolchains/llvm/prebuilt/*/bin/aarch64-linux-android26-clang)
cc=${toolchain[0]}
test -x "$cc"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$root/target}"
mkdir -p "$CARGO_TARGET_DIR"
CARGO_TARGET_DIR=$(cd "$CARGO_TARGET_DIR" && pwd)
export CARGO_TARGET_AARCH64_LINUX_ANDROID_LINKER="$cc"
export CC_aarch64_linux_android="$cc"
export AR_aarch64_linux_android="${cc%/*}/llvm-ar"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-4}
bash unix/build.sh
bash unix/ripgrep.sh
bash unix/downloads.sh
python3 verify-release.py --payload src/ssmcp/bin
kam build .
cp "$CARGO_TARGET_DIR/magisk-unix/ssmcp-magisk-unix-sources.tar.gz" dist/ssmcp-unix-sources.tar.gz
cp "$CARGO_TARGET_DIR/magisk-unix/ssmcp-unix-downloads-sources.tar.gz" dist/
cache="${XDG_CACHE_HOME:-$HOME/.cache}/ssmcp/magisk-unix"
cp "$cache/ripgrep-16.0.0.crate" dist/ripgrep-16.0.0.crate
cp CHANGELOG.md dist/ssmcp-unix-changelog.md
python3 verify-release.py --release dist
