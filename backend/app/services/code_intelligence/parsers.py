from functools import lru_cache

import tree_sitter
import tree_sitter_java
import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript


@lru_cache(maxsize=1)
def _python_language() -> tree_sitter.Language:
    return tree_sitter.Language(tree_sitter_python.language())


@lru_cache(maxsize=1)
def _javascript_language() -> tree_sitter.Language:
    return tree_sitter.Language(tree_sitter_javascript.language())


@lru_cache(maxsize=1)
def _typescript_language() -> tree_sitter.Language:
    return tree_sitter.Language(tree_sitter_typescript.language_typescript())


@lru_cache(maxsize=1)
def _tsx_language() -> tree_sitter.Language:
    return tree_sitter.Language(tree_sitter_typescript.language_tsx())


@lru_cache(maxsize=1)
def _java_language() -> tree_sitter.Language:
    return tree_sitter.Language(tree_sitter_java.language())


class ParserRegistry:
    """Lazy registry of Tree-sitter Parser instances, one per grammar."""

    def __init__(self) -> None:
        self._parsers: dict[str, tree_sitter.Parser] = {}

    def get_parser(self, grammar_key: str) -> tree_sitter.Parser | None:
        if grammar_key in self._parsers:
            return self._parsers[grammar_key]

        lang: tree_sitter.Language | None = None
        if grammar_key == "python":
            lang = _python_language()
        elif grammar_key == "javascript":
            lang = _javascript_language()
        elif grammar_key == "typescript":
            lang = _typescript_language()
        elif grammar_key == "tsx":
            lang = _tsx_language()
        elif grammar_key == "java":
            lang = _java_language()

        if lang is None:
            return None

        parser = tree_sitter.Parser(lang)
        self._parsers[grammar_key] = parser
        return parser
