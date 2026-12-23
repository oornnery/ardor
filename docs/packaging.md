# Packaging an app

How to ship an app built on ardor as a single program or an installer. Every recipe uses the sample app below.

## The sample app

```text
hello/
├── pyproject.toml
├── LICENSE
├── CHANGELOG
└── src/hello/
    ├── __init__.py
    └── __main__.py
```

`src/hello/__main__.py`:

```python
from ardor import App, Button, Column, State, Text


class Counter(State):
    count: int = 0

    def inc(self) -> None:
        self.count += 1


def view(s: Counter):
    with Column(align="center", justify="center", grow=True, gap=4):
        yield Text(str(s.count), size="xl", weight="bold")
        yield Button("Add", on_click=Counter.inc, variant="primary")


def main() -> None:
    App(Counter(), view, title="Hello").run()


if __name__ == "__main__":
    main()
```

`pyproject.toml`:

```toml
[project]
name = "hello"
version = "0.0.1"
description = "Sample ardor app."
requires-python = ">=3.14"
license = "MIT"
license-files = ["LICENSE"]  # Briefcase reads the PEP 639 fields
dependencies = ["pyardor"]

[project.scripts]
hello = "hello.__main__:main"

[dependency-groups]
dev = ["pyinstaller", "briefcase"]

[build-system]
requires = ["uv_build>=0.9,<0.20"]
build-backend = "uv_build"

[tool.briefcase]
project_name = "Hello"
bundle = "com.example"
version = "0.0.1"

[tool.briefcase.app.hello]
formal_name = "Hello"
description = "Sample ardor app."
sources = ["src/hello"]
requires = ["pyardor"]

[tool.briefcase.app.hello.windows]
requirement_installer_args = ["--no-binary", "proxy-tools"]  # see "Wheel-only installs"
```

## Check a build

Every build below is checked without showing a window:

```sh
./hello --headless --smoke 3          # prints {"mode": "native", "mounted_nodes": 4, "ok": true}
./hello --screenshot shot.png         # saves a PNG of the page and closes
```

`--smoke` reports `"ok": false` when the page did not mount, which is what a missing `static/` folder looks like.

## PyInstaller

ardor loads its page from package data (`ardor/static`, `ardor/libs`). PyInstaller does not collect it by itself:
`--collect-data ardor` is the one flag the app needs. Existing hooks cover pywebview and PySide6.

Linux, one folder (`dist/hello/hello`, about 670 MB with Qt WebEngine):

```sh
uv run pyinstaller --noconfirm --windowed --name hello --collect-data ardor src/hello/__main__.py
```

Linux, one file (`dist-onefile/hello`, about 260 MB, slower start while it unpacks):

```sh
uv run pyinstaller --noconfirm --windowed --onefile --name hello --collect-data ardor --distpath dist-onefile \
  src/hello/__main__.py
```

Windows uses the system WebView2 (built into Windows 11), so the build is the same command with `.exe` output;
`--windowed` drops the console window:

```powershell
uv run pyinstaller --noconfirm --windowed --name hello --collect-data ardor src\hello\__main__.py
uv run pyinstaller --noconfirm --windowed --onefile --name hello --collect-data ardor --distpath dist-onefile `
  src\hello\__main__.py
```

The one-file `hello.exe` (about 17 MB) is the portable build: copy it and run it, nothing to install.
A `--windowed` exe has no console, so `--smoke` prints nothing there; check it with `--screenshot`.

## AppImage

Built from the PyInstaller one-folder output with [appimagetool](https://github.com/AppImage/appimagetool/releases).
The AppDir needs three files next to the program:

`AppRun` (executable):

```sh
#!/bin/sh
exec "$(dirname "$(readlink -f "$0")")/usr/bin/hello/hello" "$@"
```

`hello.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=Hello
Exec=hello
Icon=hello
Categories=Utility;
```

`hello.png`: a 256×256 PNG icon (the name matches `Icon=`).

```sh
mkdir -p Hello.AppDir/usr/bin
cp -a dist/hello Hello.AppDir/usr/bin/
cp AppRun hello.desktop hello.png Hello.AppDir/
chmod -R a+rX Hello.AppDir   # PySide6 ships a 0700 folder; other users could not read it
ARCH=x86_64 ./appimagetool-x86_64.AppImage Hello.AppDir Hello-x86_64.AppImage
./Hello-x86_64.AppImage --headless --smoke 3
```

The result is about 240 MB. Without FUSE (containers, CI), add `--appimage-extract-and-run` as the first argument
to both appimagetool and the AppImage. An AppImage runs on systems with the same or a newer glibc than the one it
was built on; PySide6 6.12 wheels need glibc 2.34 or newer.

## Briefcase

[Briefcase](https://briefcase.readthedocs.io) builds native installers from the `[tool.briefcase]` block above.
It warns and stops on a few things the app must have: `license` and `license-files` in `[project]`, and a changelog
file (`CHANGELOG`, plain name; Arch's `makepkg` looks for that exact name).

Linux system package (on the distribution it targets; Briefcase's Python must be the system `python3` version):

```sh
uv sync -p /usr/bin/python3
uv run briefcase create linux system
uv run briefcase build linux system
uv run briefcase package linux system --adhoc-sign
```

Windows `.msi` (Briefcase needs `git` on the PATH and downloads WiX itself). On Windows Briefcase installs wheels
only, so the `requirement_installer_args` line in the block above is required:

```powershell
uv run briefcase create windows
uv run briefcase build windows
uv run briefcase package windows --adhoc-sign
```

The installer lands in `dist\Hello-0.0.1.msi`, about 16 MB.

## Android

The same `App(...).run()` works in an Android app. Briefcase makes the APK and its first run downloads a JDK and the
Android SDK, whose licences it asks you to accept. The app has the server of `--web` inside it, on 127.0.0.1 with a token,
and Toga's web view shows it.

`examples/android` is a whole project, for the app in `examples/pocket`. The part that Android needs:

```toml
[tool.briefcase.app.hello.android]
requires = ["pyardor>=0.0.51", "toga-android==0.6.0"]
base_theme = "Theme.Material3.DayNight"
android_abis = ["arm64-v8a", "x86_64"]
build_gradle_dependencies = ["androidx.appcompat:appcompat:1.7.1", "com.google.android.material:material:1.13.0"]
```

```sh
cd examples/android
uvx --python 3.14 briefcase package android -p debug-apk
```

The APK lands in `dist/Pocket-0.0.1.debug.apk`, about 48 MB with the two processors above; one of them (`arm64-v8a` is
that of phones, `x86_64` that of the emulator) makes it smaller. After a change in the code, run
`briefcase update android` before `package`. An app for the store is an `aab`, signed: see Briefcase's
[Android page](https://briefcase.readthedocs.io/en/stable/reference/platforms/android/gradle.html).

- `run()` returns at once on Android, which has its own loop. Leave it as the last line.
- When the system theme or the language changes Android starts the screen again; the state stays.
- `open_file`, `save_file` and the file fields do not work: Toga's web view has no file picker and no downloads.
  `notify` shows a toast. `Tray`, `Menu` and `open_window` are those of `--web`.
- `Terminal` and `LanguageServers` need programs that a phone does not have.

## Wheel-only installs

pywebview requires `proxy-tools`, which is published as a source archive only. pywebview imports it at startup, so
it cannot be left out. An install that refuses source builds fails:

```text
$ uv pip install --only-binary :all: pyardor
  Because proxy-tools==0.1.0 has no usable wheels ...
```

Allow that one package to build from source (it is pure Python and builds in a second):

```sh
uv pip install --only-binary :all: --no-binary proxy-tools pyardor
pip install --only-binary :all: --no-binary proxy-tools pyardor
```

`uv sync` builds it from source by default, so the PyInstaller recipe needs no flag. Briefcase does the same on
Linux; on Windows it installs wheels only and needs the `requirement_installer_args` line shown in the sample app.

## Licences

The wheel ships the licence of each bundled library next to its code: `ardor/libs/<name>/LICENSE` (CodeMirror MIT,
Leaflet BSD-2-Clause, Mermaid MIT, pdf.js Apache-2.0, xterm.js MIT) and `ardor/static/LUCIDE-LICENSE.txt` (Lucide ISC).
PyInstaller's `--collect-data ardor` and Briefcase copy them into the build with the rest of the package.
The same files are listed in the wheel's `dist-info/licenses`.
An app that ships ardor must keep those files and its own `LICENSE`.

## System packages for CI

Ubuntu, to build and run a Linux build headless (the same list ardor's own CI installs):

```sh
sudo apt-get update
sudo apt-get install -y xvfb libegl1 libgl1 libxkbcommon0 libxkbcommon-x11-0 libnss3 libxcomposite1 \
  libxdamage1 libxrandr2 libxtst6 libxkbfile1 libasound2t64 libdbus-1-3 libfontconfig1 libxcb-cursor0
```

`--screenshot` and `--headless` use Qt's offscreen platform, so they run with no display; `xvfb-run -a` is only
needed for a window that is shown. Windows runners need nothing extra: WebView2 is part of the system.
