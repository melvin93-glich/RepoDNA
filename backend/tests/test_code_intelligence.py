from pathlib import Path

from app.schemas.analysis import FileMetrics
from app.services.code_intelligence.engine import CodeIntelligenceEngine


def _fm(path: str, language: str, size_bytes: int = 100) -> FileMetrics:
    ext = Path(path).suffix.lower() or "<none>"
    return FileMetrics(
        path=path,
        language=language,
        category="programming",
        extension=ext,
        size_bytes=size_bytes,
        total_lines=10,
        blank_lines=0,
        comment_lines=0,
        code_lines=10,
    )


def test_python_classify_exact_metrics(tmp_path: Path) -> None:
    code = (
        "def classify(x, items):\n"
        "    if x > 0 and x < 10:\n"
        "        for i in items:\n"
        "            if i:\n"
        "                return i\n"
        "    elif x == 0:\n"
        "        return 0\n"
        "    return None\n"
    )
    (tmp_path / "sample.py").write_text(code, encoding="utf-8")
    engine = CodeIntelligenceEngine()
    res = engine.analyze(tmp_path, [_fm("sample.py", "Python")])
    fn = res.files[0].functions[0]
    assert fn.name == "classify"
    assert fn.cyclomatic_complexity == 6
    assert fn.branch_count == 3
    assert fn.loop_count == 1
    assert fn.max_nesting_depth == 3
    assert fn.parameter_count == 2
    assert fn.length_lines == 8
    assert fn.start_line == 1
    assert fn.end_line == 8


def test_js_exact_metrics(tmp_path: Path) -> None:
    code = (
        "function f(a, b) {\n"
        "  if (a && b) {\n"
        "    return a ? 1 : 2;\n"
        "  } else if (b) {\n"
        "    for (const x of b) { try { g(x) } catch (e) {} }\n"
        "  }\n"
        "  return b || a;\n"
        "}\n"
    )
    (tmp_path / "sample.js").write_text(code, encoding="utf-8")
    engine = CodeIntelligenceEngine()
    res = engine.analyze(tmp_path, [_fm("sample.js", "JavaScript")])
    fn = res.files[0].functions[0]
    assert fn.name == "f"
    assert fn.cyclomatic_complexity == 8
    assert fn.branch_count == 3
    assert fn.loop_count == 1
    assert fn.max_nesting_depth == 3
    assert fn.length_lines == 8


def test_java_switch_and_records(tmp_path: Path) -> None:
    code = (
        "package com.example;\n"
        "import java.util.List;\n"
        "public class Demo {\n"
        "  public Demo(int x) {}\n"
        "  public int sw(int x) {\n"
        "    switch (x) {\n"
        "      case 1: return 1;\n"
        "      case 2: return 2;\n"
        "      default: return 0;\n"
        "    }\n"
        "  }\n"
        "}\n"
    )
    (tmp_path / "Demo.java").write_text(code, encoding="utf-8")
    engine = CodeIntelligenceEngine()
    res = engine.analyze(tmp_path, [_fm("Demo.java", "Java")])
    f = res.files[0]
    assert f.package_name == "com.example"
    assert f.class_count == 1
    assert f.classes[0].method_count == 2
    sw_fn = next(fn for fn in f.functions if fn.name == "sw")
    assert sw_fn.cyclomatic_complexity == 3


def test_nested_function_excluded_and_self_excluded(tmp_path: Path) -> None:
    code = (
        "class Box:\n"
        "    def outer(self, a):\n"
        "        def inner(b):\n"
        "            if b:\n"
        "                return b\n"
        "            return 0\n"
        "        return inner(a)\n"
    )
    (tmp_path / "box.py").write_text(code, encoding="utf-8")
    res = CodeIntelligenceEngine().analyze(tmp_path, [_fm("box.py", "Python")])
    funcs = {fn.qualified_name: fn for fn in res.files[0].functions}
    assert funcs["Box.outer"].parameter_count == 1
    assert funcs["Box.outer"].cyclomatic_complexity == 1
    assert funcs["outer.inner"].cyclomatic_complexity == 2


def test_deep_nesting_2000_levels_does_not_crash(tmp_path: Path) -> None:
    lines = ["def deep(x):"]
    for i in range(2000):
        lines.append(" " * (i + 1) + "if x:")
    lines.append(" " * 2001 + "return x")
    (tmp_path / "deep.py").write_text("\n".join(lines), encoding="utf-8")
    res = CodeIntelligenceEngine(max_parse_file_bytes=20_000_000).analyze(
        tmp_path, [_fm("deep.py", "Python", size_bytes=100)]
    )
    assert res.files[0].parse_status in ("ok", "partial_syntax_errors")


def test_syntax_error_minified_oversized_and_unsupported(tmp_path: Path) -> None:
    (tmp_path / "broken.py").write_text("def ok():\n    return 1\n\ndef bad(:\n", encoding="utf-8")
    (tmp_path / "app.min.js").write_text("function a(){return 1}", encoding="utf-8")
    (tmp_path / "big.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "styles.css").write_text("body {}", encoding="utf-8")

    res = CodeIntelligenceEngine(max_parse_file_bytes=2).analyze(
        tmp_path,
        [
            _fm("broken.py", "Python", size_bytes=1),
            _fm("app.min.js", "JavaScript", size_bytes=1),
            _fm("big.py", "Python", size_bytes=100),
            _fm("styles.css", "CSS", size_bytes=1),
        ],
    )
    by_path = {f.path: f for f in res.files}
    assert by_path["broken.py"].parse_status == "partial_syntax_errors"
    assert by_path["broken.py"].function_count >= 1
    assert by_path["app.min.js"].parse_status == "skipped_generated"
    assert by_path["big.py"].parse_status == "skipped_too_large"
    assert by_path["styles.css"].parse_status == "unsupported_language"
