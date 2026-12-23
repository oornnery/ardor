# 0002: Android and iOS

- Status: Android accepted (0.0.51), iOS draft
- Date: 2026-12-23
- Issue: [#24](https://github.com/oornnery/ardor/issues/24)

## Context

An ardor app is Python plus a page in the system's web view. Phones have both, but Qt WebEngine does not run there and
`pywebview`, which opens the window on desktop, covers only one of the two:

| Piece             | Android                                                                       | iOS                                    |
| ----------------- | ----------------------------------------------------------------------------- | -------------------------------------- |
| Python 3.14       | Official binaries; Briefcase builds apps with it                              | Officially supported by CPython        |
| Web view          | `pywebview` 6.2 has a backend, with `js_api` and `evaluate_js`                | None in `pywebview`; Toga has `WebView` |
| Page to Python    | `addJavascriptInterface`, in that backend                                     | Not offered by `toga.WebView`          |
| Python to page    | `evaluate_js`                                                                 | `evaluate_javascript`                  |

The page is ready for a narrow screen and a finger (0.0.51); what is left is listed under "Screen and touch".

## Proposal

**One app shell, made with Briefcase, and one transport that works on both systems.**

The transport is the one of `--web`, inside the app: the server listens on 127.0.0.1 of the phone, the web view opens
it, and the token of the run goes in the address. It exists, it is tested, and it needs only two things from the web
view: open an address and run JavaScript. `toga.WebView` does both on Android and iOS, so there is one shell and not
two. Another app on the phone can reach the port but not the token.

The app's own `pyproject.toml` describes the build, as in `examples/android`; ardor adds no command for it.

The API does not change. What a phone does not have answers in one way each:

| Feature                        | On a phone                                                                       |
| ------------------------------ | -------------------------------------------------------------------------------- |
| `Tray`                         | Ignored, with one warning, as with `--web`                                       |
| `Menu` of the window           | Ignored. An app that needs those actions puts them in a `DropdownMenu`           |
| `open_window`                  | Raises, as with `--web`. A page or a `Drawer` takes its place                    |
| `App(size=)`                   | Ignored: the app has the whole screen                                            |
| `keys=` and shortcuts          | Work with a physical keyboard. Nothing may depend on them alone                  |
| `save_file`                    | Raises. Toga's web view has no downloads; the share sheet would take its place   |
| `open_file`                    | Raises. Toga's web view has no file picker                                       |
| `notify`                       | A toast. The system's notifications need the bridge below                        |
| `store`                        | The app's private folder                                                         |
| `Terminal`, `LanguageServers`  | Raise: a phone app cannot start programs                                         |
| Back button (Android)          | Closes the open layer (dialog, sheet, menu), then goes back a page, then leaves  |

Screen and touch, which also help a small window on desktop:

- Done in 0.0.50 and 0.0.51: below 48 rem the `Sidebar` is a drawer, a `BottomNav` holds the main pages, a `Dialog` rises
  from the bottom and a `Table` scrolls sideways; targets have 44 px with a coarse pointer; a drag starts after the finger
  rests, so that a swipe scrolls.
- Next: a tooltip on a long press; safe areas (notch, home bar) outside the `AppShell`; the on-screen keyboard, which
  must not cover the field in use.

What an app needs and the desktop never asked for, behind one small native bridge per system:

- `ask_permission("microphone", on_result=)`: Android and iOS grant it while the app runs. On desktop it answers yes.
- `is_phone()`: for an app that draws another page there.
- A secret store: Keystore on Android, Keychain on iOS. What to keep in it, and when to ask, is the app's business.

Life of the app: a new theme or language makes Android start the screen again, and the session of the process goes on in
it. The system may also end the process in the background: what must survive that goes to `store` as it changes.

How to test:

1. Touch and small screens on desktop, headless, at 390 x 844 with touch events. This runs in CI with the other tests.
2. An Android emulator in CI on Linux: install the app, open the showcase, tap, type, rotate.
3. An iOS simulator needs macOS: by hand at each release until the macOS jobs are back.

Steps, each one useful alone:

1. Small screens and touch in the components. Worth it even if phones never come.
2. Done in 0.0.51: `examples/pocket` in a Briefcase app on Android, measured below.
3. The same on iOS.
4. The native bridge: files, notifications, permissions.

## Measured on Android

Pocket, debug APK, on the emulator (Android 16, x86_64, four cores, web view 133) of a computer busy with other work:

| What                                       | Result                                    |
| ------------------------------------------ | ----------------------------------------- |
| Cold start until the screen shows          | 2.9 to 3.5 s                              |
| Click until the page changes               | 20 ms median, 145 ms the slowest of 24    |
| Click until the next frame                 | 39 ms median                              |
| APK with two processors                    | 48 MB                                     |

The median click is inside the 50 ms this plan set as its limit. The start is at the 3 s limit: about 1 s is Android
opening the process, 0.5 s is Python and 1.1 s the imports and the app.

## Alternatives

- **The `pywebview` backend on Android and another shell on iOS.** No port, and faster on Android. It leaves two shells
  and two transports to keep. Worth it only if the port turns out slow in step 2.
- **Native widgets, as React Native does.** A second renderer per system, and the look of the library is lost.
- **The app on a server and the phone as a browser** ([0001](0001-web-mode-for-many-users.md)). Simpler, and enough for
  a team tool. It needs a network and gives nothing of the phone.
- **Python compiled to WebAssembly in the page.** No threads or sockets as the library uses them, and a large download.

## Consequences

- Better: one code base for desktop and phone, and small windows on desktop improve on the way.
- Worse: Briefcase and Toga to follow, app stores with their own rules, and an iOS build that needs a Mac.
- To watch: package size, start time, and dependencies of the app that have no build for phones.
