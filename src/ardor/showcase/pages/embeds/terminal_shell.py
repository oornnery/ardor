"""A tiny fake shell for the Terminal page: it answers four commands and runs nothing."""

from __future__ import annotations

from datetime import datetime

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
