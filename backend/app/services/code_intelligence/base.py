from tree_sitter import Node


def decode_text(node: Node | None) -> str:
    """Safely decode a Tree-sitter node's bytes as UTF-8 with replacement."""
    if node is None or node.text is None:
        return ""
    return node.text.decode("utf-8", errors="replace")


def start_line(node: Node) -> int:
    """Return 1-based start line."""
    return node.start_point.row + 1


def end_line(node: Node) -> int:
    """Return 1-based inclusive end line."""
    return node.end_point.row + 1


def strip_quotes(text: str) -> str:
    """Strip surrounding single, double, or backtick quotes from a string literal."""
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"', "`"):
        return text[1:-1]
    return text
