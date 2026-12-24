# SSMCP Unix Runtime

Independent ARM64 Android runtime companion for [SSMCP](https://github.com/LIghtJUNction/ssmcp)'s Magisk module. The original four Unix tools are built from the same pinned source recipe as the bundled runtime.

| Tool | Version/source |
|---|---|
| Bash | 5.3 with patches 001–020; static PIE |
| BusyBox | 1.38.0, selected applets; static PIE |
| jq | 1.8.2 with bundled Oniguruma; static PIE |
| ripgrep | 16.0.0, built for Android Bionic with NDK API 26 |
| curl | 8.24.0, Android API 26+ with static OpenSSL 3.5.10 |
| aria2c | 1.37.0, Android API 26+ with static OpenSSL 3.5.10, BitTorrent and Metalink disabled |
| CA trust bundle | Mozilla CA certificate extract 2026-12-03 (MPL-2.0), pinned and refreshed in future releases |
| musl | 1.2.6, static libc for the first three tools |

This is a **Magisk runtime companion**, not a schema-1 SSMCP MCP manifest. It contains no SSMCP credentials, device configuration, incoming network server, sudo wrapper, applet install service or authorization policy. It does not export any MCP tool or grant root privileges to existing callers. The SSMCP main module owns its HOME, TMPDIR, sudo policy, local directories and mount authorizations. Installing this companion requires ordinary Magisk user approval.

## Install or update

1. Install/update the main [SSMCP Magisk module](https://github.com/LIghtJUNction/ssmcp/releases/latest). Main module versions without runtime-companion support continue to use the bundled runtime.
2. On the [runtime release page](https://github.com/LIghtJUNction/ssmcp-android-unix/releases/latest), download `ssmcp-unix-arm64.zip` and `SHA256SUMS`. Verify the ZIP as a trusted owner, then select it in Magisk's **Install from storage**. Reboot.
3. The updated main module selects the installed companion only when it is enabled, has runtime API 1 and passes ownership and file checks. Otherwise it uses its own bundled tools. Disabling/removing the companion and rebooting restores the main module's bundled tools. Existing SSMCP configuration, policy and user files are preserved.

Runtime versions are independent of SSMCP versions. Magisk's update JSON points to the newest published compatible ZIP; review its release notes before updating. No automatic shell/network download is performed by the SSMCP daemon.

## Build

Linux x86_64, GNU cross compiler (aarch64-linux-gnu-gcc / binutils, ARM64 Linux headers), GNU make, standard autotools environment, Rust with `aarch64-linux-android`, Android NDK r30 (30.0.16248370, API 26 compiler for target), Python 3.11+, and KAM. QEMU is optional for host smoke tests. Example:

```sh
export ANDROID_NDK_HOME=/path/to/android-ndk
rustup target add aarch64-linux-android
bash build-release.sh
```

Build downloads pinned original sources and verifies their SHA-256 before extracting. `dist/` has the Magisk ZIP, original Unix source archive, corresponding ripgrep crate, release notes/update JSON and checksums. The source archive contains the original Bash/BusyBox/musl/jq source tarballs, patches and exact recipe, satisfying source redistribution; ripgrep is supplied separately. This repository carries the MIT-licensed recipe; each bundled upstream component remains under its own license. Build and packaging do not install on your phone.

## Runtime contract

`/data/adb/modules/ssmcp-unix/runtime-api` is a file containing exactly `1`. API 1 continues to require the original four executables. Compatible newer main modules may also select the optional `curl`, `aria2c` and `cacert.pem` trio, with the same ownership/link checks. Older main modules continue to consume only the original four tools. Directories and files must be root-owned and not writable by non-root; symlinks and hard links are rejected. The companion has no own boot task or system overlay. Main module package still includes a complete fallback, so older devices need no migration step and disabling the add-on never removes the main SSMCP state.

## Device-local downloads

On a compatible newer main module, use the existing authorized non-root shell and a destination that its UID may write. For example, download a user-authorized HTTPS file with `curl --disable --fail --location --proto '=https' --proto-redir '=https' --output "$HOME/file" https://example.org/file` or `aria2c --no-conf=true --enable-rpc=false --dir="$HOME" --out=file https://example.org/file`. Inspect provenance and checksum before using a download. Prefer curl when redirects must remain HTTPS; aria2 follows its normal redirect behavior. The tools verify HTTPS certificates against the pinned CA bundle, not the Android user-installed CA store; this bundle is refreshed by a reviewed runtime release. Neither tool starts on boot, opens a listening service by default, or grants new access. No automatic fetch, script execution, proxy, or root grant is installed. The existing shell network and file access policy applies. Download bytes traverse the device's own network (normal Wi-Fi/mobile data charges may apply), rather than the SSMCP relay; later fetching a file through the relay still consumes relay traffic.

The download recipe and all original tarballs/CA data are included in the separate `ssmcp-unix-downloads-sources.tar.gz` sidecar; upstream licenses and NDK notices accompany the binaries. SHA-256 pins use the upstream GitHub releases for curl and OpenSSL, the upstream aria2 tarball independently matching the OpenWrt package checksum, and curl's dated Mozilla CA extract checksum. The module is ARM64 only; x86_64 Android is not a supported runtime package.

Run `python3 tests/downloads-https.py --curl /path/to/curl --aria2c /path/to/aria2c` with executables for the test environment. The fixture uses an ephemeral loopback HTTPS server and self-signed test CA, checks rejection without trust and bytes after adding only that fixture CA. Host execution is reference coverage, not Android device acceptance.
