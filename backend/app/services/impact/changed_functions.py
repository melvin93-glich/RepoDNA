from app.schemas.code import CodeAnalysis
from app.schemas.impact import ChangedFunction, ChangedFunctionsSection


def find_changed_functions(
    code_analysis: CodeAnalysis | None,
    hunk_ranges: dict[str, list[tuple[int, int]]] | None,
    unavailable_reason: str | None = None,
) -> ChangedFunctionsSection:
    if code_analysis is None or hunk_ranges is None:
        return ChangedFunctionsSection(
            status="unavailable",
            reason=unavailable_reason or "Target snapshot or diff hunks unavailable.",
            items=[],
        )

    if not hunk_ranges:
        return ChangedFunctionsSection(status="ok", items=[])

    by_path = {f.path: f for f in code_analysis.files}
    touched: list[ChangedFunction] = []

    for path in sorted(hunk_ranges.keys()):
        ranges = hunk_ranges[path]
        f_rec = by_path.get(path)
        if f_rec is None or not ranges:
            continue
        for fn in f_rec.functions:
            if any(fn.start_line <= h_end and fn.end_line >= h_start for h_start, h_end in ranges):
                touched.append(
                    ChangedFunction(
                        path=path,
                        qualified_name=fn.qualified_name,
                        start_line=fn.start_line,
                        end_line=fn.end_line,
                        cyclomatic_complexity=fn.cyclomatic_complexity,
                        max_nesting_depth=fn.max_nesting_depth,
                    )
                )

    return ChangedFunctionsSection(status="ok", items=touched)
