# 0001: Web mode for many users

- Status: draft
- Date: 2026-12-23
- Issue: [#33](https://github.com/oornnery/ardor/issues/33)

## Context

`--web` serves one person on 127.0.0.1. One process holds one `Session`, so one state: a second tab takes the screen
from the first. The only guard is a random token in the address, and the server refuses any other `Host`.

That is right for its two uses today: running an app without a window, and developing. It cannot serve an internal
tool that a team opens in the browser. The renderer and the protocol are ready
for it: a component does not know which transport it runs on.

What one more user costs today (Python side, 20 sessions in one process):

| App                | Memory per session | Threads per session |
| ------------------ | ------------------ | ------------------- |
| Two components     | 56 KB              | 1                   |
| The whole showcase | 511 KB             | 1                   |

Memory is not the limit. Threads are: a worker per session, an SSE connection that holds a thread of the server, and two
pools that grow with use.

## Proposal

**Web mode has two uses, and they stay apart.**

1. `--web` stays as it is: one local person, stdlib only, no login.
2. `ardor.asgi(make_app)` returns an ASGI application to mount in a FastAPI or Starlette project, with its own extra
   (`pyardor[web]`). The project around it brings the server, HTTPS, login and database. ardor brings the screen.

```python
def make_app(user: User) -> App:
    return App(Dash(user=user), view)


api = FastAPI()
api.mount("/app", ardor.asgi(make_app, user=current_user, origins=["https://tools.example.com"]))
```

What it needs:

| Part        | Choice                                                                                                                                             |
| ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Transport   | WebSocket, with the same JSON messages. One connection per tab, no SSE thread                                                                      |
| State       | One `Session` per tab, made by `make_app` after `user=` answers. Nothing is shared between two of them unless the app shares it                    |
| Login       | Not ardor's. `user=` is a function of the request that returns the user or refuses. It runs before the socket is accepted                          |
| CSRF        | `origins=` is required and checked on the handshake, because a browser sends cookies to a WebSocket from any site                                  |
| Reconnect   | The session waits 60 s for its tab after a drop, then closes. A new tab or a restart of the server starts from `make_app`                          |
| Threads     | One bounded pool for the process instead of a worker and pools per session. The order of the events of one session is kept by a queue per session   |
| Limits      | Sessions per user, sessions in total, messages per second, bytes per message. Over a limit: refuse and log, never grow                             |
| Files       | Uploads and downloads belong to a session and go away with it. `App(media=)` is checked per session                                                |
| Local power | `Terminal`, `LanguageServers`, `open_path`, `Tray` and the file dialogs act on the server's machine: `asgi` refuses them at start unless allowed    |
| Errors      | The page gets a short message with an id; the traceback stays in the log                                                                           |

Module state has to be checked for leaks between users before the first release. The caches of `DataTable` and
`DataView` are per process: their keys must never let one user's rows answer another's.

Steps, each one useful alone:

1. A shared pool in `Session`. Native mode gains fewer threads, and nothing else changes.
2. The ASGI transport with one session per tab, for a single user.
3. `user=`, `origins=` and the limits, with a test that two users never see each other's state.
4. A load test: 200 open tabs, and the click-to-patch time at that load goes in the README.

Several processes behind a balancer need sticky sessions. Sharing a session between processes is out of scope.

## Alternatives

- **Grow `--web` until it serves many.** It is built on `http.server`, which is not made for the open internet. Login,
  HTTPS and limits would be written again, badly.
- **ardor with its own login and user table.** Every project already has one, and it would be the part that ages worst.
- **Keep the state in the browser or in a shared store**, so that any process can answer. State holds handlers and
  plain Python objects; making all of it serialisable would change the API for every app.
- **Public pages (a site, a blog).** They need HTML in the first answer, for search engines and slow phones. A page
  that lives on a socket is the wrong tool; Jinja does it better.
- **Do nothing.** Fine as long as nobody asks for an app shared by a team.

## Consequences

- Better: a team tool runs from one place, with the same code as the desktop app.
- Worse: an optional dependency, a second web transport to keep, and a security surface that desktop apps do not have.
- To watch: a handler that blocks holds a thread of the shared pool; one user with many tabs; caches at module level.
