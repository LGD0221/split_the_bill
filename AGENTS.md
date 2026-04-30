# Project Guide

## Overview
`split_the_bill` is a Python bill-splitting tool with CLI, Flet cross-platform GUI, and legacy Tkinter desktop UI entrypoints.

The calculation core is shared by both modes:
- `scripts/core.py`: algorithm selection and split calculation.
- `scripts/models.py`: money parsing, data models, cent-based amount handling.
- `scripts/storage.py`: JSON bill serialization.
- `scripts/algorithms/`: settlement algorithms.
- `scripts/split_the_bill.py`: CLI.
- `scripts/flet_app.py`: primary cross-platform GUI for Windows, Android, and iOS-compatible builds.
- `scripts/gui_app.py`: legacy Tkinter desktop GUI fallback.

## Environment Requirements
- Recommended conda environment name: `split_the_bill`.
- Recommended Python: `3.11`.
- CLI runtime dependencies: Python standard library only.
- Primary GUI dependency: `flet==0.84.0` and `flet-cli==0.84.0`.
- Legacy desktop UI dependency: `tkinter`.
  - Conda Python on Windows normally includes Tcl/Tk.
  - On some Linux systems, install system package `python3-tk` if using system Python.
- Build dependency: `pyinstaller`.
- Windows Flet desktop/APK builds require symlink support; in practice, enable Windows Developer Mode first.

Create/update the conda environment with:

```powershell
conda env create -f environment.yml
conda activate split_the_bill
```

If the environment already exists:

```powershell
conda env update -f environment.yml --prune
conda activate split_the_bill
```

The project has been built locally with:

```powershell
D:\miniconda\envs\split_the_bill\python.exe
```

## Common Commands
Run tests:

```powershell
python -m unittest discover -s tests -v
```

Run CLI:

```powershell
python scripts\split_the_bill.py
python scripts\split_the_bill.py --algorithm max-centered
```

Run GUI:

```powershell
python scripts\flet_app.py
```

Run legacy Tkinter GUI:

```powershell
python scripts\gui_app.py
```

Build legacy PyInstaller one-folder apps:

```powershell
pyinstaller --clean --noconfirm split_the_bill_cli.spec
pyinstaller --clean --noconfirm split_the_bill_gui.spec
```

Build Flet apps:

```powershell
python scripts\build_flet.py windows
python scripts\build_flet.py apk
python scripts\build_flet.py ipa
```

The helper script redirects Flutter/Flet caches into project-local `.flet_build_home/` and `.flet_tmp/` directories before invoking `flet_cli`.
If `HTTP_PROXY` / `HTTPS_PROXY` are set, the helper also propagates proxy settings to Java and Gradle. On Windows it additionally enables `Windows-ROOT` trust store and `TLSv1.2` flags for Gradle downloads.

Android builds require Android SDK/Flutter toolchain availability. iOS builds require macOS, Xcode, and Apple signing.

## Build Lessons
- Do not call raw `flet build ...` directly for normal project builds. Use `scripts/build_flet.py` so Flutter/Flet caches, temp directories, Android SDK, JDK, proxy flags, and Windows-specific TLS settings stay consistent.
- The first Flet build on a new machine can download several GB of Flutter/Android toolchain data into `.flet_build_home/`. Reuse that cache across builds; do not clear it unless it is corrupted or disk pressure requires it.
- If Windows Flet builds fail immediately with symlink-related errors, enable Windows Developer Mode first. That is a hard prerequisite for plugin-based desktop and Android builds on this machine.
- If a Windows desktop build reaches C++ plugin compilation and fails once with transient `Permission denied` on `.obj` files, retry the same `python scripts\build_flet.py windows` command before deeper surgery. One rerun was sufficient in practice.
- Flet `0.84.0` desktop packaging is sensitive to API drift. In this project, use `page.services.append(...)` instead of `page.register_service(...)`, pass button labels as the first positional `content` argument instead of `text=...`, and use `ft.Alignment.CENTER` instead of `ft.alignment.center`.
- Keep the startup exception fallback in `scripts/flet_app.py`. When the packaged desktop app fails before first render, the traceback is written to `%TEMP%\split_the_bill_flet_startup.log`, which is the fastest way to distinguish a Flet runtime API mismatch from a packaging failure.
- When packaging the Windows Flet zip archive, keep the top-level folder name inside the zip the same as the archive base name, e.g. `split_the_bill_flet_windows_x64.zip` should contain a top-level `split_the_bill_flet_windows_x64/` folder.
- Android builds can succeed on Windows, but the first successful run may need to install local Android SDK packages and NDK under `.flet_build_home\Android\sdk`. Expect that run to take much longer than incremental rebuilds.
- If an APK build is interrupted, leftover `python.exe` / `java.exe` build processes may still be running in the background. Stop those old build processes before retrying, otherwise you risk conflicting incremental state.
- When building behind a proxy, set `HTTP_PROXY` and `HTTPS_PROXY` in the shell before invoking `scripts/build_flet.py apk`. The helper will forward them to Java and Gradle; without that, Google Maven downloads may fail even if Python-side downloads work.

## Development Notes
- Keep money values internally as integer cents; do not reintroduce `float` for financial calculations.
- Keep `DebtMatcher` as the default algorithm.
- Keep `MaxCentered` available as a legacy algorithm.
- Avoid committing generated outputs: `build/`, `dist/`, `release/`, `__pycache__/`, and test temp directories are ignored.
- When changing calculation behavior, update both tests and README examples.
