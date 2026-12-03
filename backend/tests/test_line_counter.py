from app.services.line_counter import count_lines


def test_empty_file() -> None:
    c = count_lines("", "Python")
    assert (c.total, c.blank, c.comment, c.code) == (0, 0, 0, 0)


def test_blank_and_hash_comments() -> None:
    text = "\n  \n# comment\n\t# indented comment\nx = 1  # trailing\n"
    c = count_lines(text, "Python")
    assert c.total == 5
    assert c.blank == 2
    assert c.comment == 2
    assert c.code == 1
    assert c.total == c.blank + c.comment + c.code


def test_c_style_line_and_block_comments() -> None:
    text = "// single\r\n/*\r\n * block\r\n */\r\nint x = 1; /* trailing */\r\nint y = 2;"
    c = count_lines(text, "C")
    assert c.total == 6
    assert c.blank == 0
    assert c.comment == 4
    assert c.code == 2
    assert c.total == c.blank + c.comment + c.code


def test_html_comments() -> None:
    text = "<!-- header -->\n<div>\n<!--\nmulti\n-->\n</div>"
    c = count_lines(text, "HTML")
    assert c.total == 6
    assert c.comment == 4
    assert c.code == 2
    assert c.total == c.blank + c.comment + c.code
