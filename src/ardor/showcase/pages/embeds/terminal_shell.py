"""The shell behind the Terminal page: a real one on a pseudo-terminal (`Pty`), or, on Windows and under `--web`, a
tiny fake that answers four commands and runs nothing. A page served over HTTP must never get a shell on this machine.
"""

from __future__ import annotations

import atexit
import os
import shutil
import signal
import struct
import sys
from collections.abc import Generator
from contextlib import suppress
from datetime import datetime

if os.name == "posix":
    import fcntl
    import termios

REAL = os.name == "posix" and "--web" not in sys.argv  # `App.run` reads `--web` from the same command line
READ_MAX = 65_536  # bytes per read: each chunk is one event of the queue

RESET = "\x1b[0m"
PROMPT = "\x1b[32m$\x1b[0m "
BANNER = f"ardor demo terminal. Type \x1b[1mhelp\x1b[0m. Nothing here runs a real shell.\r\n{PROMPT}"
HELP = "help   this list\r\nclear  clear the screen\r\ncolors show the 16 colors\r\ndate   the time now\r\n"


def colors() -> str:
    names = "".join(f"\x1b[{30 + i}m{i:>3}{RESET}" for i in range(8))
    bright = "".join(f"\x1b[{90 + i}m{i + 8:>3}{RESET}" for i in range(8))
    return f"{names}\r\n{bright}\r\n"


def answer(line: str) -> str:
    """The text a command prints, `"\\x1bc"` (reset) for `clear`, and nothing for an empty line."""
    match line.strip():
        case "":
            return ""
        case "help":
            return HELP
        case "clear":
            return "\x1bc"
        case "colors":
            return colors()
        case "date":
            return f"{datetime.now().astimezone():%a %d %b %Y %H:%M:%S %Z}\r\n"
        case other:
            return f"\x1b[31mcommand not found:\x1b[0m {other.split()[0]}\r\n"


class Pty:
    """One shell (`$SHELL`, or /bin/sh) on a pseudo-terminal, killed by `stop` and when the app exits. POSIX only.

    `posix_spawn` and not `fork`: the app has threads, and a forked child of a threaded process may deadlock.
    """

    def __init__(self) -> None:
        self.pid = 0
        self.fd = -1
        self.size = (80, 24)

    def start(self, argv: list[str] | None = None) -> None:
        argv = argv or [os.environ.get("SHELL") or "/bin/sh"]
        master, slave = os.openpty()  # both close on exec: the child opens the slave by name
        name = os.ttyname(slave)
        os.close(slave)
        try:
            self.pid = _spawn(argv, name)
        except OSError:
            os.close(master)
            raise
        self.fd = master
        self.resize(*self.size)

    @staticmethod
    def read(pid: int, fd: int) -> Generator[bytes, None, int]:
        """The output of shell `pid` until it exits; runs in a `background` thread, owns the terminal's `fd` (it closes
        it, so no other thread can read a reused fd number) and returns `pid`."""
        try:
            while True:
                try:
                    data = os.read(fd, READ_MAX)
                except OSError:  # EIO once the shell exits and its side of the terminal closes
                    return pid
                if not data:
                    return pid
                yield data
        finally:
            os.close(fd)

    def write(self, text: str) -> None:
        if self.fd >= 0:
            with suppress(OSError):  # the shell just exited: `read` ends and the page is told
                os.write(self.fd, text.encode())

    def resize(self, cols: int, rows: int) -> None:
        self.size = (cols, rows)
        if self.fd >= 0:
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def stop(self, pid: int | None = None) -> None:
        """Kill the shell (its end of the terminal closes and `read` ends); with `pid`, only if it is still the current
        one."""
        if not self.pid or pid not in (None, self.pid):
            return
        with suppress(ProcessLookupError):
            os.killpg(self.pid, signal.SIGKILL)  # the shell leads its own group (setsid): its jobs go too
        with suppress(ProcessLookupError):
            os.kill(self.pid, signal.SIGKILL)  # stopped before its setsid ran: no group yet
        with suppress(ChildProcessError):
            os.waitpid(self.pid, 0)
        self.pid, self.fd = 0, -1


def _spawn(argv: list[str], tty: str) -> int:
    """Start `argv` in a session of its own with `tty` as its controlling terminal (job control, Ctrl+C)."""
    env = {**os.environ, "TERM": "xterm-256color"}
    actions = [(os.POSIX_SPAWN_OPEN, 0, tty, os.O_RDWR, 0), (os.POSIX_SPAWN_DUP2, 0, 1), (os.POSIX_SPAWN_DUP2, 0, 2)]
    try:  # after setsid, opening the terminal makes it the controlling one
        return os.posix_spawnp(argv[0], argv, env, file_actions=actions, setsid=True)
    except NotImplementedError, PermissionError:  # uv's Linux builds lack it; macOS refuses it
        if shutil.which("setsid"):  # util-linux
            return os.posix_spawnp("setsid", ["setsid", "--ctty", *argv], env, file_actions=actions)
    # shortcut: no session of its own on macOS, so no job control and no Ctrl+C there; upgrade when a Mac can test it
    return os.posix_spawnp(argv[0], argv, env, file_actions=actions)


SHELL = Pty()
EXITED = "\r\n\x1b[2m[the shell exited; press a key to start another]\x1b[0m\r\n"
if REAL:
    atexit.register(SHELL.stop)
