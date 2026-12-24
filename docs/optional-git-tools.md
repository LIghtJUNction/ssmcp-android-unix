# Optional local Git tools (proposal)

The released runtime **v1.1.0** remains unchanged. Git and GitHub CLI (`gh`)
are not included or supported yet. Keep the lightweight API 1 runtime and
its fallback intact; put any future Git tools in an independently reviewed
optional package, installed only by explicit local choice.

## Candidate sources

Use the [Termux Android package recipes at 737ee777](https://github.com/termux/termux-packages/tree/737ee7771f3e85983cd8a5c04c594841955f842c/packages)
as a compatibility reference, not as relocatable binary artifacts.

| Component | Candidate source | License |
| --- | --- | --- |
| Git 2.98.0 | [Git recipe and upstream source checksum](https://github.com/termux/termux-packages/blob/737ee7771f3e85983cd8a5c04c594841955f842c/packages/git/build.sh) | GPL-2.0 |
| gh 2.108.0 | [gh recipe and upstream source checksum](https://github.com/termux/termux-packages/blob/737ee7771f3e85983cd8a5c04c594841955f842c/packages/gh/build.sh) | MIT |

These candidate versions and checksums are recorded by the Termux recipes;
the upstream source bytes and dependency pins still need verification before
a build. Git's HTTPS helper and dependencies include libcurl, expat, iconv,
OpenSSL, PCRE2 and zlib. Verify relocation outside Termux, including its helper
and template paths, before packaging. Linux ARM64 archives are not Android
artifacts. GitHub CLI does not officially support Android; see
[upstream compatibility statement](https://github.com/cli/cli/issues/13924).
If an Android-native gh candidate cannot satisfy the acceptance conditions,
release neither a Linux substitute nor a claim of gh support.

## Acceptance conditions

- Android Bionic ARM64/API 26-compatible build from pinned source and
  toolchain; verify ELF architecture, interpreter and all needed libraries.
  Package a complete, validated runtime or reject the candidate.
- Pin all dependency sources; include corresponding sources and licenses
  (including Git's GPL obligations), complete manifest, binary hashes and
  exact build provenance. Preserve the bundled CA and certificate checks.
- Keep the package optional and local. No installation hook, incoming
  service, automatic execution, authentication, token provisioning, elevated
  access or new remote capabilities. Keep user data and credentials separate.
- Test Git against a disposable local repository only, including a local
  clone and content round trip; test gh version/help without credentials.
  Validate a controlled loopback HTTPS rejection/acceptance fixture and check
  exact bytes for Git HTTPS. Host results are not Android target acceptance.
- Verify ordinary Android non-root behavior, declared paths, package
  integrity, genuine fallback when disabled and complete cleanup of only
  test-owned artifacts. Require separate independent review before release.

This document is a packaging plan, not an installable package, command
contract or release announcement.
