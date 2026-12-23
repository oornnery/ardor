"""The language servers and linters ardor knows how to start. None ships with it: only what is on the PATH is used."""

from __future__ import annotations

import shutil
from dataclasses import dataclass

from ..components.code_editor import resolve_language

WEB = ("javascript", "typescript", "jsx", "tsx")


@dataclass(frozen=True, slots=True)
class KnownServer:
    """A server ardor can start: `command` is its argv, `lint` marks one that only finds problems."""

    name: str
    command: tuple[str, ...]
    languages: tuple[str, ...]
    lint: bool = False


# for one language, the first installed one that is not `lint` is the default
KNOWN = (
    KnownServer("ty", ("ty", "server"), ("python",)),
    KnownServer("basedpyright", ("basedpyright-langserver", "--stdio"), ("python",)),
    KnownServer("pyright", ("pyright-langserver", "--stdio"), ("python",)),
    KnownServer("pylsp", ("pylsp",), ("python",)),
    KnownServer("ruff", ("ruff", "server"), ("python",), lint=True),
    KnownServer("typescript-language-server", ("typescript-language-server", "--stdio"), WEB),
    KnownServer("vtsls", ("vtsls", "--stdio"), WEB),
    KnownServer("biome", ("biome", "lsp-proxy"), (*WEB, "json", "css"), lint=True),
    KnownServer("vscode-json", ("vscode-json-language-server", "--stdio"), ("json",)),
    KnownServer("vscode-html", ("vscode-html-language-server", "--stdio"), ("html",)),
    KnownServer("vscode-css", ("vscode-css-language-server", "--stdio"), ("css", "scss")),
    KnownServer("yaml-language-server", ("yaml-language-server", "--stdio"), ("yaml",)),
    KnownServer("taplo", ("taplo", "lsp", "stdio"), ("toml",)),
    KnownServer("tombi", ("tombi", "lsp"), ("toml",)),
    KnownServer("marksman", ("marksman", "server"), ("markdown",)),
    KnownServer("rumdl", ("rumdl", "server"), ("markdown",), lint=True),
    KnownServer("sqls", ("sqls",), ("sql",)),
    KnownServer("rust-analyzer", ("rust-analyzer",), ("rust",)),
    KnownServer("gopls", ("gopls",), ("go",)),
    KnownServer("clangd", ("clangd",), ("cpp",)),
    KnownServer("bash-language-server", ("bash-language-server", "start"), ("shell",)),
    KnownServer("docker-langserver", ("docker-langserver", "--stdio"), ("dockerfile",)),
    KnownServer("lua-language-server", ("lua-language-server",), ("lua",)),
    KnownServer("jdtls", ("jdtls",), ("java",)),
    KnownServer("kotlin-lsp", ("kotlin-lsp", "--stdio"), ("kotlin",)),
    KnownServer("ruby-lsp", ("ruby-lsp",), ("ruby",)),
    KnownServer("solargraph", ("solargraph", "stdio"), ("ruby",)),
    KnownServer("intelephense", ("intelephense", "--stdio"), ("php",)),
    KnownServer("phpactor", ("phpactor", "language-server"), ("php",)),
    KnownServer("sourcekit-lsp", ("sourcekit-lsp",), ("swift",)),
    KnownServer("csharp-ls", ("csharp-ls",), ("csharp",)),
    KnownServer("dart", ("dart", "language-server"), ("dart",)),
    KnownServer("metals", ("metals",), ("scala",)),
    KnownServer("haskell-language-server", ("haskell-language-server-wrapper", "--lsp"), ("haskell",)),
    KnownServer("clojure-lsp", ("clojure-lsp",), ("clojure",)),
    KnownServer("neocmakelsp", ("neocmakelsp", "stdio"), ("cmake",)),
)


def known_servers(language: str) -> tuple[KnownServer, ...]:
    """Every server ardor knows for a language name (`"python"`) or a file name (`"app.py"`), installed or not."""
    name = resolve_language(language)
    return tuple(server for server in KNOWN if name in server.languages)


def installed_servers(language: str) -> tuple[KnownServer, ...]:
    """The ones of `known_servers` whose program is on the PATH, the default first."""
    return tuple(server for server in known_servers(language) if shutil.which(server.command[0]))
