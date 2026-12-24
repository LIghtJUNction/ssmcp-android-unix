#!/usr/bin/env bash
# The independent Android download executables link an audited static TLS library.
set -euo pipefail
umask 022
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1735689600
unset CC CXX CFLAGS CPPFLAGS CXXFLAGS LDFLAGS LIBS PKG_CONFIG_PATH PKG_CONFIG_LIBDIR
recipe=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
ndk=${ANDROID_NDK_HOME:-${ANDROID_NDK_ROOT:-${ANDROID_NDK:-}}}
: "${ndk:?Set ANDROID_NDK_HOME}"
ndk=$(cd "$ndk" && pwd)
grep -Fxq "Pkg.Revision = 30.0.16248370" "$ndk/source.properties" || { echo "Use pinned Android NDK r30 (30.0.16248370)" >&2; exit 1; }
chains=("$ndk"/toolchains/llvm/prebuilt/*/bin)
tools=${chains[0]}
[[ -x "$tools/aarch64-linux-android26-clang" ]] || exit 1
export PATH="$tools:$PATH"
cache="${XDG_CACHE_HOME:-$HOME/.cache}/ssmcp/magisk-unix"
target="${CARGO_TARGET_DIR:-$recipe/../target}/magisk-unix"
bin="$recipe/../src/ssmcp/bin"
# Corresponding source sidecar can run offline after extraction.
if [[ -f "$recipe/curl-8.24.0.tar.xz" ]]; then cache=$recipe; target=$recipe/target; bin=$recipe/bin; fi
mkdir -p "$cache" "$target" "$bin"
target=$(cd "$target" && pwd)
tmp=$(mktemp -d "$target/download.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
jobs=${CARGO_BUILD_JOBS:-4}
mkdir "$tmp/sources" "$tmp/payload"
cp "$recipe"/{downloads.sh,downloads.lock} "$tmp/sources/"
while read -r sha url; do
    name=${url##*/}
    if ! printf '%s  %s\n' "$sha" "$cache/$name" | sha256sum --check --status; then
        [[ "$cache" != "$recipe" ]] || { echo "Invalid locked source: $name" >&2; exit 1; }
        curl -fsSL --proto '=https' --retry 2 --max-time 240 -o "$tmp/$name" "$url"
        printf '%s  %s\n' "$sha" "$tmp/$name" | sha256sum --check
        install -m644 "$tmp/$name" "$cache/$name"
    fi
    cp "$cache/$name" "$tmp/sources/$name"
done <"$recipe/downloads.lock"
cd "$tmp"
tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner \
    --mode='u=rwX,go=rX' -cf - sources | gzip -n -1 > "$target/ssmcp-unix-downloads-sources.tar.gz"
key=$({ sha256sum < "$target/ssmcp-unix-downloads-sources.tar.gz"; "$tools/clang" --version; cat "$ndk/source.properties"; } | sha256sum | cut -d' ' -f1)
if [[ -d "$target/downloads-$key" ]]; then cp -p "$target/downloads-$key/"* "$bin/"; exit 0; fi
for arch in curl-8.24.0.tar.xz aria2-1.37.0.tar.xz openssl-3.5.10.tar.gz; do tar -xf "sources/$arch"; done
export ANDROID_NDK_ROOT="$ndk"
(
 cd openssl-3.5.10
 ./Configure android-arm64 -D__ANDROID_API__=26 no-shared no-tests no-module --prefix="$tmp/ssl" --libdir=lib
 make -j"$jobs" build_libs
 make install_dev
)
export CC="$tools/aarch64-linux-android26-clang" CXX="$tools/aarch64-linux-android26-clang++"
export AR="$tools/llvm-ar" RANLIB="$tools/llvm-ranlib" STRIP="$tools/llvm-strip"
export CFLAGS="-O2 -ffile-prefix-map=$tmp=." CXXFLAGS="-O2 -ffile-prefix-map=$tmp=." 
export CPPFLAGS="-I$tmp/ssl/include" LDFLAGS="-L$tmp/ssl/lib"
# Host pkg-config libraries must never enter the Android artifacts.
export PKG_CONFIG_LIBDIR="$tmp/ssl/lib/pkgconfig"
ca=/data/local/ssmcp/bin/cacert.pem
(
 cd curl-8.24.0
 ./configure --host=aarch64-linux-android --build="$(./config.guess)" --disable-shared --enable-static \
     --with-openssl="$tmp/ssl" --with-ca-bundle="$ca" --without-ca-path --without-ca-fallback \
     --without-libpsl --without-zlib --without-brotli --without-zstd --without-libidn2 \
     --without-nghttp2 --without-nghttp3 --without-ngtcp2 --without-libssh2 --without-librtmp \
     --disable-ldap --disable-ldaps --disable-telnet --disable-dict --disable-gopher --disable-tftp \
     --disable-rtsp --disable-pop3 --disable-imap --disable-smtp --disable-smb --disable-mqtt --disable-ftp --disable-file
 make -j"$jobs"
 "$STRIP" -o ../payload/curl src/curl
)
(
 cd aria2-1.37.0
 LDFLAGS="$LDFLAGS -static-libstdc++" ./configure --host=aarch64-linux-android --build="$(./config.guess)" \
     --disable-nls --disable-bittorrent --disable-metalink --disable-shared --enable-static \
     --without-gnutls --without-libnettle --without-libgcrypt --without-libgmp --without-sqlite3 \
     --without-libxml2 --without-libexpat --without-libz --without-libssh2 --without-libcares \
     --with-ca-bundle="$ca"
 make -j"$jobs"
 "$STRIP" -o ../payload/aria2c src/aria2c
)
install -m644 sources/cacert-2026-12-03.pem payload/cacert.pem
install -m644 curl-8.24.0/COPYING payload/curl-COPYING
install -m644 aria2-1.37.0/COPYING payload/aria2-COPYING
install -m644 openssl-3.5.10/LICENSE.txt payload/openssl-LICENSE
install -m644 "$ndk/NOTICE" payload/android-ndk-NOTICE
install -m644 "$recipe/downloads.lock" payload/downloads-sources.lock
chmod 755 payload/curl payload/aria2c
for elf in payload/curl payload/aria2c; do
    "$tools/llvm-readelf" -Whl "$elf" > headers
    grep -q 'Machine:.*AArch64' headers
    grep -q 'Type:.*DYN' headers
    grep -q '/system/bin/linker64' headers
    # Only Android's public system ABI can be dynamically required.
    while read -r dep; do case "$dep" in libc.so|libm.so|libdl.so|liblog.so|libandroid.so) ;; *) echo "Unexpected ABI dependency: $dep" >&2; exit 1;; esac; done \
       < <("$tools/llvm-readelf" -d "$elf" | sed -n 's/.*NEEDED.*\[\(.*\)\]/\1/p')
done
mv payload "$target/downloads-$key"
cp -p "$target/downloads-$key/"* "$bin/"
