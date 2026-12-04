from pathlib import Path

from app.schemas.analysis import FileMetrics
from app.services.code_intelligence.engine import CodeIntelligenceEngine
from app.services.dependency.analyzer import DependencyAnalyzer


def _fm(path: str, language: str) -> FileMetrics:
    return FileMetrics(
        path=path,
        language=language,
        category="programming",
        extension=Path(path).suffix.lower(),
        size_bytes=100,
        total_lines=10,
        blank_lines=0,
        comment_lines=0,
        code_lines=10,
    )


def test_python_and_js_and_java_dependency_resolution(tmp_path: Path) -> None:
    # Python: pkg/__init__.py, pkg/a.py, pkg/b.py (circular), unresolved relative, stdlib, 3rd-party
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "pkg" / "a.py").write_text(
        "import os\nimport requests\nfrom . import b\nfrom .missing import x\n",
        encoding="utf-8",
    )
    (tmp_path / "pkg" / "b.py").write_text("from pkg import a\n", encoding="utf-8")

    # JS/TS with tsconfig paths
    (tmp_path / "tsconfig.json").write_text(
        '{\n  // comment\n  "compilerOptions": { "baseUrl": ".", "paths": { "@/*": ["src/*"] } },\n}\n',
        encoding="utf-8",
    )
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "util.ts").write_text("export const x = 1;\n", encoding="utf-8")
    (tmp_path / "src" / "index.tsx").write_text(
        "import { x } from '@/util';\nimport React from 'react';\nimport { y } from '@scope/pkg';\n",
        encoding="utf-8",
    )

    # Java
    (tmp_path / "A.java").write_text(
        "package com.app;\nimport java.util.List;\nimport com.app.B;\npublic class A {}\n",
        encoding="utf-8",
    )
    (tmp_path / "B.java").write_text("package com.app;\npublic class B {}\n", encoding="utf-8")

    # Isolated
    (tmp_path / "iso.py").write_text("x = 1\n", encoding="utf-8")

    scan_files = [
        _fm("pkg/__init__.py", "Python"),
        _fm("pkg/a.py", "Python"),
        _fm("pkg/b.py", "Python"),
        _fm("src/util.ts", "TypeScript"),
        _fm("src/index.tsx", "TypeScript"),
        _fm("A.java", "Java"),
        _fm("B.java", "Java"),
        _fm("iso.py", "Python"),
    ]
    ca = CodeIntelligenceEngine().analyze(tmp_path, scan_files)
    da = DependencyAnalyzer().analyze(ca, root=tmp_path)

    edges = {(e.source, e.target) for e in da.edges}
    assert ("pkg/a.py", "pkg/b.py") in edges
    assert ("pkg/b.py", "pkg/a.py") in edges
    assert ("src/index.tsx", "src/util.ts") in edges
    assert ("A.java", "B.java") in edges

    assert da.summary.circular_dependency_group_count == 1
    assert da.summary.total_unresolved_imports == 1
    assert da.summary.isolated_file_count >= 1
    assert abs(sum(n.pagerank for n in da.nodes) - 1.0) < 1e-4

    ext_pkgs = {p.package: p.category for p in da.summary.top_external_packages}
    assert ext_pkgs["os"] == "stdlib"
    assert ext_pkgs["requests"] == "third_party"
    assert "@scope/pkg" in ext_pkgs
