from tree_sitter import Node

from app.schemas.code import (
    ClassMetrics,
    FunctionMetrics,
    ImportStatement,
    ParameterInfo,
)
from app.services.code_intelligence.base import decode_text, end_line, start_line, strip_quotes

_NAMED_FUNC_NODES = frozenset(
    {
        "function_declaration",
        "generator_function_declaration",
        "method_definition",
    }
)


def _is_named_assigned_func(node: Node) -> bool:
    if node.type not in ("arrow_function", "function_expression"):
        return False
    parent = node.parent
    if parent is None:
        return False
    return parent.type in (
        "variable_declarator",
        "pair",
        "public_field_definition",
        "field_definition",
    )


def _extract_js_params(params_node: Node | None) -> list[ParameterInfo]:
    if params_node is None:
        return []
    params: list[ParameterInfo] = []
    for child in params_node.children:
        ctype = child.type
        if ctype in ("(", ")", ",", "type_annotation"):
            continue
        if ctype == "identifier":
            params.append(ParameterInfo(name=decode_text(child)))
        elif ctype in ("required_parameter", "optional_parameter"):
            pat = child.child_by_field_name("pattern") or child.child_by_field_name("name")
            name = decode_text(pat) if pat else decode_text(child)
            ann = decode_text(child.child_by_field_name("type")) or None
            has_def = child.child_by_field_name("value") is not None
            params.append(ParameterInfo(name=name, annotation=ann, has_default=has_def))
        elif ctype == "assignment_pattern":
            left = child.child_by_field_name("left")
            params.append(ParameterInfo(name=decode_text(left), has_default=True))
        elif ctype == "rest_pattern":
            params.append(ParameterInfo(name=decode_text(child)))
        elif ctype in ("object_pattern", "array_pattern"):
            params.append(ParameterInfo(name=decode_text(child)))
    return params


def _compute_js_body_metrics(body_node: Node | None) -> tuple[int, int, int, int]:
    if body_node is None:
        return 1, 0, 0, 0

    decisions = 0
    branches = 0
    loops = 0
    max_depth = 0

    stack: list[tuple[Node, int]] = [(body_node, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > max_depth:
            max_depth = depth

        ntype = node.type
        if node is not body_node and (
            ntype in _NAMED_FUNC_NODES or _is_named_assigned_func(node) or ntype == "class_declaration"
        ):
            continue

        next_depth = depth
        if ntype in (
            "if_statement",
            "for_statement",
            "for_in_statement",
            "while_statement",
            "do_statement",
            "switch_statement",
            "try_statement",
        ):
            next_depth = depth + 1
            if next_depth > max_depth:
                max_depth = next_depth

        if ntype == "if_statement":
            decisions += 1
            branches += 1
        elif ntype == "ternary_expression":
            decisions += 1
            branches += 1
        elif ntype == "switch_case":
            decisions += 1
            branches += 1
        elif ntype in ("for_statement", "for_in_statement", "while_statement", "do_statement"):
            decisions += 1
            loops += 1
        elif ntype == "catch_clause":
            decisions += 1
        elif ntype == "binary_expression":
            op = decode_text(node.child_by_field_name("operator"))
            if op in ("&&", "||", "??"):
                decisions += 1

        for child in reversed(node.children):
            if child.type in ("else_clause", "catch_clause", "finally_clause"):
                stack.append((child, depth))
            else:
                stack.append((child, next_depth))

    return 1 + decisions, branches, loops, max_depth


def _extract_js_import(node: Node) -> ImportStatement | None:
    line = start_line(node)
    if node.type == "import_statement":
        source_node = node.child_by_field_name("source")
        if source_node is None:
            return None
        mod = strip_quotes(decode_text(source_node))
        is_type_only = "import type " in decode_text(node)
        is_rel = mod.startswith("./") or mod.startswith("../") or mod in (".", "..")
        return ImportStatement(
            module=mod,
            kind="import",
            imported_names=[],
            line=line,
            is_relative=is_rel,
            is_type_only=is_type_only,
        )

    if node.type == "export_statement":
        source_node = node.child_by_field_name("source")
        if source_node is None:
            return None
        mod = strip_quotes(decode_text(source_node))
        is_rel = mod.startswith("./") or mod.startswith("../") or mod in (".", "..")
        return ImportStatement(
            module=mod,
            kind="export_from",
            imported_names=[],
            line=line,
            is_relative=is_rel,
        )

    if node.type == "call_expression":
        fn_node = node.child_by_field_name("function")
        args_node = node.child_by_field_name("arguments")
        if fn_node is None or args_node is None:
            return None
        fn_text = decode_text(fn_node)
        if fn_text not in ("require", "import"):
            return None
        named_args = [c for c in args_node.children if c.type not in ("(", ")", ",")]
        if len(named_args) != 1 or named_args[0].type != "string":
            return None
        mod = strip_quotes(decode_text(named_args[0]))
        is_rel = mod.startswith("./") or mod.startswith("../") or mod in (".", "..")
        return ImportStatement(
            module=mod,
            kind="require" if fn_text == "require" else "dynamic_import",
            imported_names=[],
            line=line,
            is_relative=is_rel,
        )

    return None


def extract_javascript(
    root: Node,
) -> tuple[list[FunctionMetrics], list[ClassMetrics], list[ImportStatement]]:
    functions: list[FunctionMetrics] = []
    classes: list[ClassMetrics] = []
    imports: list[ImportStatement] = []

    stack: list[tuple[Node, list[str], list[str]]] = [(root, [], [])]
    while stack:
        node, class_stack, func_stack = stack.pop()
        ntype = node.type

        if ntype in ("import_statement", "export_statement"):
            imp = _extract_js_import(node)
            if imp is not None:
                imports.append(imp)
            if ntype == "import_statement":
                continue

        if ntype == "call_expression":
            imp = _extract_js_import(node)
            if imp is not None:
                imports.append(imp)

        if ntype in ("class_declaration", "interface_declaration", "enum_declaration"):
            cname = decode_text(node.child_by_field_name("name"))
            kind_map = {
                "class_declaration": "class",
                "interface_declaration": "interface",
                "enum_declaration": "enum",
            }
            bases: list[str] = []
            interfaces: list[str] = []
            for child in node.children:
                if child.type == "class_heritage":
                    for sub in child.children:
                        if sub.type == "extends_clause":
                            val = sub.child_by_field_name("value")
                            if val is not None:
                                bases.append(decode_text(val))
                        elif sub.type == "implements_clause":
                            for impl_child in sub.children:
                                if impl_child.type not in ("implements", ","):
                                    interfaces.append(decode_text(impl_child))
                elif child.type == "extends_type_clause":
                    for sub in child.children:
                        if sub.type not in ("extends", ","):
                            bases.append(decode_text(sub))

            body = node.child_by_field_name("body")
            method_names: list[str] = []
            if body is not None:
                for child in body.children:
                    if child.type == "method_definition":
                        mname = decode_text(child.child_by_field_name("name"))
                        if mname:
                            method_names.append(mname)

            classes.append(
                ClassMetrics(
                    name=cname,
                    kind=kind_map[ntype],  # type: ignore[arg-type]
                    bases=bases,
                    interfaces=interfaces,
                    start_line=start_line(node),
                    end_line=end_line(node),
                    methods=method_names,
                    method_count=len(method_names),
                )
            )
            if body is not None:
                new_cstack = [*class_stack, cname]
                for child in reversed(body.children):
                    stack.append((child, new_cstack, func_stack))
            continue

        if ntype in _NAMED_FUNC_NODES or _is_named_assigned_func(node):
            if ntype in _NAMED_FUNC_NODES:
                fname = decode_text(node.child_by_field_name("name"))
                kind = "method" if ntype == "method_definition" else "function"
                if kind == "method" and fname == "constructor":
                    kind = "constructor"
            else:
                parent = node.parent
                assert parent is not None
                if parent.type == "variable_declarator":
                    fname = decode_text(parent.child_by_field_name("name"))
                elif parent.type == "pair":
                    fname = decode_text(parent.child_by_field_name("key"))
                else:
                    fname = decode_text(parent.child_by_field_name("name"))
                kind = "arrow_function" if ntype == "arrow_function" else "function_expression"

            is_method = kind in ("method", "constructor") and len(class_stack) > 0
            parent_class = class_stack[-1] if is_method else None
            if func_stack:
                qname = ".".join([*func_stack, fname])
            elif parent_class:
                qname = f"{parent_class}.{fname}"
            else:
                qname = fname

            params = _extract_js_params(node.child_by_field_name("parameters"))
            body = node.child_by_field_name("body")
            cc, branches, loops, max_nest = _compute_js_body_metrics(body)
            s_line = start_line(node)
            e_line = end_line(node)

            functions.append(
                FunctionMetrics(
                    name=fname,
                    qualified_name=qname,
                    kind=kind,  # type: ignore[arg-type]
                    start_line=s_line,
                    end_line=e_line,
                    length_lines=e_line - s_line + 1,
                    parameters=params,
                    parameter_count=len(params),
                    cyclomatic_complexity=cc,
                    branch_count=branches,
                    loop_count=loops,
                    max_nesting_depth=max_nest,
                    parent_class=parent_class,
                )
            )
            if body is not None:
                new_fstack = [*func_stack, fname]
                for child in reversed(body.children):
                    stack.append((child, class_stack, new_fstack))
            continue

        for child in reversed(node.children):
            stack.append((child, class_stack, func_stack))

    return functions, classes, imports
