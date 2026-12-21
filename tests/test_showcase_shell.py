"""The showcase Terminal's real shell: a process on a pseudo-terminal, its output read back, its size set."""

import os

import pytest

from ardor.showcase.pages.embeds.terminal_shell import Pty

pytestmark = pytest.mark.skipif(os.name != "posix", reason="the pseudo-terminal is POSIX only")


def run(argv: list[str], size: tuple[int, int] = (80, 24)) -> tuple[bytes, int]:
    shell = Pty()
    shell.size = size
    shell.start(argv)
    reader = Pty.read(shell.pid, shell.fd)
    chunks = []
    try:
        while True:
            chunks.append(next(reader))
    except StopIteration as end:
        pid = end.value
    shell.stop(pid)
    assert shell.pid == 0
    return b"".join(chunks), pid


def test_a_command_on_the_pty_prints_its_output_and_the_reader_ends_with_its_pid():
    out, pid = run(["/bin/sh", "-c", "echo hi"])
    assert out == b"hi\r\n"
    assert pid > 0


def test_the_pty_has_the_size_the_terminal_reported():
    out, _ = run(["/bin/sh", "-c", "stty size"], size=(100, 30))
    assert out.strip() == b"30 100"


def test_stop_ignores_a_shell_that_is_no_longer_the_current_one():
    shell = Pty()
    shell.start(["/bin/sh", "-c", "sleep 5"])
    current = shell.pid
    shell.stop(current + 1)
    assert shell.pid == current
    reader = Pty.read(current, shell.fd)
    shell.stop()
    assert shell.pid == 0
    assert list(reader) == []  # the killed shell closed its side: the reader ends at once
