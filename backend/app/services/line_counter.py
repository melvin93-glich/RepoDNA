from dataclasses import dataclass


@dataclass(frozen=True)
class LineCounts:
    total: int
    blank: int
    comment: int
    code: int


@dataclass(frozen=True)
class _CommentSyntax:
    line_comment: str | None = None
    block_start: str | None = None
    block_end: str | None = None


_SYNTAX_BY_LANGUAGE: dict[str, _CommentSyntax] = {
    "Python": _CommentSyntax(line_comment="#"),
    "YAML": _CommentSyntax(line_comment="#"),
    "Java": _CommentSyntax(line_comment="//", block_start="/*", block_end="*/"),
    "JavaScript": _CommentSyntax(line_comment="//", block_start="/*", block_end="*/"),
    "TypeScript": _CommentSyntax(line_comment="//", block_start="/*", block_end="*/"),
    "C": _CommentSyntax(line_comment="//", block_start="/*", block_end="*/"),
    "C++": _CommentSyntax(line_comment="//", block_start="/*", block_end="*/"),
    "Go": _CommentSyntax(line_comment="//", block_start="/*", block_end="*/"),
    "Rust": _CommentSyntax(line_comment="//", block_start="/*", block_end="*/"),
    "CSS": _CommentSyntax(block_start="/*", block_end="*/"),
    "HTML": _CommentSyntax(block_start="<!--", block_end="-->"),
    "JSON": _CommentSyntax(),
}


def count_lines(text: str, language: str) -> LineCounts:
    """Count total, blank, comment, and code lines using a line-based state machine.

    Known approximations:
    - Comment markers inside string literals are not recognized.
    - Python docstrings are counted as code.
    - Rust nested block comments are not handled.
    """
    if not text:
        return LineCounts(total=0, blank=0, comment=0, code=0)

    syntax = _SYNTAX_BY_LANGUAGE.get(language, _CommentSyntax())
    lines = text.splitlines()

    total = len(lines)
    blank = 0
    comment = 0
    code = 0
    in_block = False

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            if in_block:
                comment += 1
            else:
                blank += 1
            continue

        if in_block:
            comment += 1
            if syntax.block_end and syntax.block_end in stripped:
                end_idx = stripped.find(syntax.block_end)
                after = stripped[end_idx + len(syntax.block_end) :].strip()
                in_block = False
                if after and not (syntax.line_comment and after.startswith(syntax.line_comment)):
                    # Code follows block comment end on the same line: reclassify as code
                    comment -= 1
                    code += 1
            continue

        if syntax.line_comment and stripped.startswith(syntax.line_comment):
            comment += 1
            continue

        if syntax.block_start and stripped.startswith(syntax.block_start):
            if syntax.block_end and syntax.block_end in stripped[len(syntax.block_start) :]:
                end_idx = stripped.find(syntax.block_end, len(syntax.block_start))
                after = stripped[end_idx + len(syntax.block_end) :].strip()
                if after and not (syntax.line_comment and after.startswith(syntax.line_comment)):
                    code += 1
                else:
                    comment += 1
            else:
                in_block = True
                comment += 1
            continue

        # Line has code (even if it has a trailing comment or starts a block comment mid-line)
        code += 1
        if syntax.block_start and syntax.block_start in stripped:
            start_idx = stripped.find(syntax.block_start)
            rest = stripped[start_idx + len(syntax.block_start) :]
            if not (syntax.block_end and syntax.block_end in rest):
                in_block = True

    return LineCounts(total=total, blank=blank, comment=comment, code=code)
