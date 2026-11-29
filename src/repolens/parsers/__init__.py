"""Parsers module for source code analysis with extensible registry."""

from pathlib import Path
from typing import List

from repolens.parsers.base import (
    BaseParser,
    ParsedClass,
    ParsedFunction,
    ParsedImport,
    ParsedRoute,
    ParsedSource,
)
from repolens.parsers.generic import GenericParser
from repolens.parsers.go import GoParser, RustParser
from repolens.parsers.javascript import JavaScriptParser
from repolens.parsers.python import PythonParser


class ParserRegistry:
    """Extensible registry of language source code parsers."""

    def __init__(self) -> None:
        self._parsers: List[BaseParser] = [
            PythonParser(),
            JavaScriptParser(),
            GoParser(),
            RustParser(),
            GenericParser(),
        ]

    def register(self, parser: BaseParser, priority: bool = False) -> None:
        """Register a new language parser (at highest priority or before GenericParser)."""
        if priority:
            self._parsers.insert(0, parser)
        else:
            self._parsers.insert(len(self._parsers) - 1, parser)

    def get_parser(self, file_path: Path) -> BaseParser:
        """Find the matching parser for the given file or fallback to GenericParser."""
        for parser in self._parsers:
            if parser.can_parse(file_path):
                return parser
        return self._parsers[-1]


_DEFAULT_REGISTRY = ParserRegistry()


def get_parser_for_file(file_path: Path) -> BaseParser:
    """Get the appropriate parser instance for a given file."""
    return _DEFAULT_REGISTRY.get_parser(file_path)


def register_parser(parser: BaseParser, priority: bool = False) -> None:
    """Register an additional parser into the global parser registry."""
    _DEFAULT_REGISTRY.register(parser, priority=priority)


__all__ = [
    "BaseParser",
    "ParsedImport",
    "ParsedFunction",
    "ParsedClass",
    "ParsedRoute",
    "ParsedSource",
    "PythonParser",
    "JavaScriptParser",
    "GoParser",
    "RustParser",
    "GenericParser",
    "ParserRegistry",
    "get_parser_for_file",
    "register_parser",
]
