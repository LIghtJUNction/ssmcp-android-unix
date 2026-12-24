#!/usr/bin/env python3
"""Verify allowlisted ARM64 payload and create independent updater metadata."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parent
TOOLS = ("bash", "busybox", "jq", "rg", "curl", "aria2c")
LICENSES = (
    "bash-COPYING", "busybox-LICENSE", "jq-COPYING", "musl-COPYRIGHT",
    "oniguruma-COPYING", "rg-LICENSE", "unix-sources.lock",
    "cacert.pem", "curl-COPYING", "aria2-COPYING", "openssl-LICENSE",
    "android-ndk-NOTICE", "downloads-sources.lock",
)

def verify_payload(path: Path):
    for name in TOOLS + LICENSES:
        file = path / name
        assert file.is_file() and not file.is_symlink() and file.stat().st_size > 0, name
    assert set(p.name for p in path.iterdir()) == set(TOOLS + LICENSES)
    for name in TOOLS:
        file = path / name
        headers = subprocess.check_output(["readelf", "-Whl", str(file)], text=True, env=dict(os.environ, LC_ALL="C"))
        assert re.search(r"Machine:\s+AArch64", headers), name
        assert re.search(r"Type:\s+DYN", headers), name
        if name in ("rg", "curl", "aria2c"):
            assert "/system/bin/linker64" in headers, name
        else:
            assert "INTERP" not in headers, name
        if name in ("curl", "aria2c"):
            tags = subprocess.check_output(["readelf", "-Wd", str(file)], text=True, env=dict(os.environ, LC_ALL="C"))
            deps = set(re.findall(r"NEEDED.*?\[([^]]+)\]", tags))
            assert deps and deps <= {"libc.so", "libm.so", "libdl.so", "liblog.so", "libandroid.so"}, (name, deps)
            assert b"/data/local/ssmcp/bin/cacert.pem\0" in file.read_bytes(), name
    ca = path / "cacert.pem"
    assert digest(ca) == "e356a5219f234da64b8589947e3a6f1ed9fc0906358c8d354d804bf3c0ff2f12"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify_release(path):
    version = (ROOT / "VERSION").read_text().strip()
    major, minor, patch = map(int, version.split("."))
    code = major * 10000 + minor * 100 + patch
    prop = tomllib.loads((ROOT / "kam.toml").read_text())["prop"]
    assert prop["version"] == "v" + version and prop["versionCode"] == code
    archive = path / "ssmcp-unix-arm64.zip"
    expected = {f"bin/{name}" for name in TOOLS + LICENSES} | {
        "module.prop", "customize.sh", "runtime-api",
        "META-INF/com/google/android/update-binary", "META-INF/com/google/android/updater-script"
    }
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        files = [n for n in z.namelist() if not n.endswith("/")]
        assert len(files) == len(set(files)) and set(files) == expected, files
        module = dict(l.split("=", 1) for l in z.read("module.prop").decode().splitlines() if "=" in l)
        assert module["id"] == "ssmcp-unix" and module["version"] == "v" + version
        assert module["versionCode"] == str(code)
        assert z.read("runtime-api") == b"1\n"
        for name in TOOLS + LICENSES:
            assert hashlib.sha256(z.read("bin/" + name)).hexdigest() == digest(ROOT / "src/ssmcp/bin" / name), name
    # Check Corresponding Source rather than merely hashing the tarball.
    with tarfile.open(path / "ssmcp-unix-sources.tar.gz", "r:gz") as source:
        expected_sources = {"build.sh", "busybox.features", "sources.lock"}
        locks = []
        for line in (ROOT / "unix/sources.lock").read_text().splitlines():
            sha, url = line.split()
            name = url.rsplit("/", 1)[1]
            locks.append((sha, name))
            expected_sources.add(name)
        entries = source.getmembers()
        actual = [m.name.removeprefix("sources/") for m in entries if m.isfile()]
        assert len(actual) == len(set(actual)) and set(actual) == expected_sources
        assert all(m.isdir() or (m.isfile() and m.name.startswith("sources/")) for m in entries)
        for name in ("build.sh", "busybox.features", "sources.lock"):
            assert source.extractfile("sources/" + name).read() == (ROOT / "unix" / name).read_bytes()
        for sha, name in locks:
            assert hashlib.sha256(source.extractfile("sources/" + name).read()).hexdigest() == sha
    with tarfile.open(path / "ssmcp-unix-downloads-sources.tar.gz", "r:gz") as source:
        locks = [(sha, url.rsplit("/", 1)[1])
                 for sha, url in (line.split() for line in (ROOT / "unix/downloads.lock").read_text().splitlines())]
        expected = {"downloads.sh", "downloads.lock"} | {name for _, name in locks}
        entries = source.getmembers()
        actual = [m.name.removeprefix("sources/") for m in entries if m.isfile()]
        assert len(actual) == len(set(actual)) and set(actual) == expected
        assert all(m.isdir() or (m.isfile() and m.name.startswith("sources/")) for m in entries)
        for name in ("downloads.sh", "downloads.lock"):
            assert source.extractfile("sources/" + name).read() == (ROOT / "unix" / name).read_bytes()
        for sha, name in locks:
            assert hashlib.sha256(source.extractfile("sources/" + name).read()).hexdigest() == sha
        ca = source.extractfile("sources/cacert-2026-12-03.pem").read()
        assert ca == (ROOT / "src/ssmcp/bin/cacert.pem").read_bytes()
        assert (ROOT / "src/ssmcp/bin/downloads-sources.lock").read_bytes() == (ROOT / "unix/downloads.lock").read_bytes()
    crate = path / "ripgrep-16.0.0.crate"
    assert digest(crate) == "bc0622e53bb9c097500ebbd2db7f00e4ec332cd1a2432cad3f127ee21655f41b"
    base = f"https://github.com/LIghtJUNction/ssmcp-android-unix/releases/download/v{version}"
    update = {
        "version": "v" + version, "versionCode": code,
        "zipUrl": f"{base}/ssmcp-unix-arm64.zip",
        "changelog": f"{base}/ssmcp-unix-changelog.md",
    }
    (path / "ssmcp-unix-update.json").write_text(json.dumps(update, indent=2) + "\n")
    names = ("ssmcp-unix-arm64.zip", "ssmcp-unix-sources.tar.gz", "ripgrep-16.0.0.crate",
             "ssmcp-unix-update.json", "ssmcp-unix-changelog.md", "ssmcp-unix-downloads-sources.tar.gz")
    (path / "SHA256SUMS").write_text("".join(f"{digest(path / n)}  {n}\n" for n in names))
    print("PASS independent runtime ZIP allowlist, ELF architecture, hashes and update JSON")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--payload", type=Path)
    g.add_argument("--release", type=Path)
    a = p.parse_args()
    if a.payload:
        verify_payload(a.payload)
    else:
        verify_release(a.release)
