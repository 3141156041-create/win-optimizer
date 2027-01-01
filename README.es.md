# Optimizador profundo de Windows

Scan and uninstall bundled/adware apps, force-delete stubborn files,
clean junk and apply reversible optimizations. Double-click window,
10 languages.

## Features
- **Bundled-app scan**: reads registry uninstall entries, scores
  bundled/ad-popup/homepage-lock/no-publisher/temp-folder traits,
  launches the official uninstaller.
- **Force delete**: finds locking processes (Restart Manager),
  clears read-only, long-path delete, rename-then-delete, take
  ownership (admin takeown/icacls), schedule reboot delete
  (MoveFileEx). Critical system folders/processes are never touched.
- **Cleanup & optimize**: temp files, update/thumbnail caches,
  crash dumps, recycle bin; startup disable, DNS flush, power plan,
  service/visual/long-path tweaks — backed up and reversible.
- **Safety**: every destructive action needs confirmation (force
  delete needs the word DELETE); restore-point prompt first; only
  public system APIs — no drivers, no UAC/Defender bypass.
  Non-Windows shows clearly labeled demo data.

## Usage
Double-click the exe; CLI: `win-optimizer scan|apps|clean|plan <path>|delete <path> --confirm-word DELETE|update`, `--lang` switches language.

Copyright (c) 2026 离雨 / Muse (GitHub: 3141156041-create) · MIT License
