# Packaging

Double-click binary (Windows exe / desktop zip / Linux) is built by
`.github/workflows/build-release.yml` on tag `v*`:

1. `python tools/protect_build.py build` — obfuscate + encrypt the
   package into `build/protected/payload.bin` with a signed manifest.
2. PyInstaller `--onefile --windowed` with the source package excluded
   (`--exclude-module win_optimizer`); only the encrypted payload and
   `protected_loader.py` ship in the binary. Tampering with the
   payload makes the loader refuse to start.
3. `--self-test` smoke check, then publish artifact + `.sha256`.

Local run: `python pack_entry.py` (window), `python pack_entry.py
--about`, `python pack_entry.py --verify-integrity`,
`python -m win_optimizer --help` (CLI, needs `PYTHONPATH=src`).

Note: this is code protection (raise reverse-engineering cost +
tamper detection), not DRM, and not an OS code-signing certificate.
