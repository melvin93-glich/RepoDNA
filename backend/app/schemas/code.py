from typing import Literal

from pydantic import BaseModel

ParseStatus = Literal[
    "ok",
    "partial_syntax_errors",
    "unsupported_language",
    "skipped_generated",
    "skipped_too_large",
    "skipped_limit",
    "read_error",
    "failed",
]

ComplexityBand = Literal["low", "moderate", "high"]


class ParameterInfo(BaseModel):
    name: str
    annotation: str | None = None
    has_default: bool = False


class FunctionMetrics(BaseModel):
    name: str
    qualified_name: str
    kind: Literal["function", "method", "constructor", "arrow_function", "function_expression"]
    start_line: int
    end_line: int
    length_lines: int
    parameters: list[ParameterInfo]
    parameter_count: int
    cyclomatic_complexity: int
    branch_count: int
    loop_count: int
    max_nesting_depth: int
    parent_class: str | None = None


class ClassMetrics(BaseModel):
    name: str
    kind: Literal["class", "interface", "enum", "record"]
    bases: list[str]
    interfaces: list[str]
    start_line: int
    end_line: int
    methods: list[str]
    method_count: int


class ImportStatement(BaseModel):
    module: str
    kind: Literal[
        "import",
        "from_import",
        "require",
        "dynamic_import",
        "export_from",
        "static_import",
    ]
    imported_names: list[str]
    alias: str | None = None
    line: int
    is_relative: bool = False
    relative_level: int = 0
    is_type_only: bool = False
    is_wildcard: bool = False


class FileCodeAnalysis(BaseModel):
    path: str
    language: str
    parse_status: ParseStatus
    parse_message: str | None = None
    package_name: str | None = None
    functions: list[FunctionMetrics] = []
    classes: list[ClassMetrics] = []
    imports: list[ImportStatement] = []
    function_count: int = 0
    class_count: int = 0
    import_count: int = 0
    max_cyclomatic_complexity: int = 0
    avg_cyclomatic_complexity: float | None = None
    max_nesting_depth: int = 0


class FileCodeSummary(BaseModel):
    path: str
    language: str
    parse_status: ParseStatus
    parse_message: str | None = None
    function_count: int
    class_count: int
    import_count: int
    max_cyclomatic_complexity: int
    avg_cyclomatic_complexity: float | None
    max_nesting_depth: int


class LanguageCodeStats(BaseModel):
    language: str
    files_supported: int
    files_parsed: int
    files_failed: int
    functions: int
    classes: int
    imports: int


class FunctionRankItem(BaseModel):
    path: str
    qualified_name: str
    start_line: int
    value: int


class CodeAnalysisSummary(BaseModel):
    total_files: int
    supported_files: int
    parsed_files: int
    failed_files: int
    total_functions: int
    total_classes: int
    total_imports: int
    avg_cyclomatic_complexity: float | None
    max_cyclomatic_complexity: int
    files_by_parse_status: dict[str, int]
    by_language: list[LanguageCodeStats]
    top_complex_functions: list[FunctionRankItem]
    top_longest_functions: list[FunctionRankItem]
    top_deepest_functions: list[FunctionRankItem]
    warnings: list[str]
    methodology: dict[str, str]


class CodeAnalysis(BaseModel):
    status: Literal["completed", "failed", "disabled"]
    summary: CodeAnalysisSummary
    files: list[FileCodeAnalysis]


class AnnotatedImportStatement(ImportStatement):
    classification: Literal["internal", "external", "unresolved"]
    target_path: str | None = None
    package: str | None = None
    external_category: Literal["stdlib", "third_party"] | None = None


class CodeAnalysisResponse(BaseModel):
    status: str
    summary: CodeAnalysisSummary
    total: int
    limit: int
    offset: int
    items: list[FileCodeSummary]


class FileCodeAnalysisResponse(BaseModel):
    path: str
    language: str
    parse_status: ParseStatus
    parse_message: str | None = None
    functions: list[FunctionMetrics]
    classes: list[ClassMetrics]
    imports: list[AnnotatedImportStatement]
    function_count: int
    class_count: int
    import_count: int
    max_cyclomatic_complexity: int
    avg_cyclomatic_complexity: float | None
    max_nesting_depth: int
    methodology: dict[str, str]
