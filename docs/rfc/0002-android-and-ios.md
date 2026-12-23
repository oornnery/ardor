# 0002: Android and iOS

- Status: draft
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

The page itself needs work. The `AppShell` folds in a narrow window; most other components were
drawn for a desktop and a mouse: hover opens the tooltips, and a drag starts at once.

## Proposal

**One app shell, made with Briefcase, and one transport that works on both systems.**

The transport is the one of `--web`, inside the app: the server listens on 127.0.0.1 of the phone, the web view opens
it, and the token of the run goes in the address. It exists, it is tested, and it needs only two things from the web
view: open an address and run JavaScript. `toga.WebView` does both on Android and iOS, so there is one shell and not
two. Another app on the phone can reach the port but not the token.

```bash
ardor phone android   # writes a Briefcase project around the app and builds it
```

The API does not change. What a phone does not have answers in one way each:

| Feature                        | On a phone                                                                       |
| ------------------------------ | -------------------------------------------------------------------------------- |
| `Tray`                         | Ignored, with one warning, as with `--web`                                       |
| `Menu` of the window           | Ignored. An app that needs those actions puts them in a `DropdownMenu`           |
| `open_window`                  | Raises, as with `--web`. A page or a `Drawer` takes its place                    |
| `App(size=)`                   | Ignored: the app has the whole screen                                            |
| `keys=` and shortcuts          | Work with a physical keyboard. Nothing may depend on them alone                  |
| `save_file`                    | The system's share sheet                                                         |
| `open_file`                    | The page's file input, which opens the system's picker                           |
| `notify`                       | The system's notifications, with permission; a toast without it                  |
| `store`                        | The app's private folder                                                         |
| `Terminal`, `LanguageServers`  | Raise: a phone app cannot start programs                                         |
| Back button (Android)          | Closes the open layer (dialog, sheet, menu), then goes back a page               |

Screen and touch, which also help a small window on desktop:

- Below 48 rem the `Sidebar` of an `AppShell` is already a drawer and the `StatusBar` hides (0.0.50). Next: `Dialog` and
  `Popover` as a `Drawer` from the bottom, and `Table` scrolling sideways.
- Targets of 44 px with a coarse pointer. A tooltip opens on a long press.
- A drag starts after a long press, so that a finger still scrolls the page.
- Safe areas (notch, home bar) outside the `AppShell`, and the on-screen keyboard, which must not cover the field in use.

What an app needs and the desktop never asked for, behind one small native bridge per system:

- `ask_permission("microphone", on_result=)`: Android and iOS grant it while the app runs. On desktop it answers yes.
- `is_phone()`: for an app that draws another page there.
- A secret store: Keystore on Android, Keychain on iOS. What to keep in it, and when to ask, is the app's business.

Life of the app: the system may stop it in the background at any time. The state is written with `store` when it leaves
the screen and read when it returns; a session that lost its page draws it again, as `--web` does today.

How to test:

1. Touch and small screens on desktop, headless, at 390 x 844 with touch events. This runs in CI with the other tests.
2. An Android emulator in CI on Linux: install the app, open the showcase, tap, type, rotate.
3. An iOS simulator needs macOS: by hand at each release until the macOS jobs are back.

Steps, each one useful alone:

1. Small screens and touch in the components. Worth it even if phones never come.
2. A spike: the counter and the showcase in a Briefcase app on Android, with start time, click-to-patch time and the size
   of the package measured. It decides whether the rest goes on: over 3 s to open or 50 ms per click, stop.
3. The same spike on iOS.
4. `ardor phone`, the table above, and a page in the docs.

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
