from tree_sitter import Node

from app.schemas.code import (
    ClassMetrics,
    FunctionMetrics,
    ImportStatement,
    ParameterInfo,
)
from app.services.code_intelligence.base import decode_text, end_line, start_line


def _extract_java_params(params_node: Node | None) -> list[ParameterInfo]:
    if params_node is None:
        return []
    params: list[ParameterInfo] = []
    for child in params_node.children:
        if child.type == "formal_parameter":
            ann = decode_text(child.child_by_field_name("type")) or None
            name = decode_text(child.child_by_field_name("name"))
            params.append(ParameterInfo(name=name, annotation=ann))
        elif child.type == "spread_parameter":
            params.append(ParameterInfo(name=decode_text(child)))
    return params


def _compute_java_body_metrics(body_node: Node | None) -> tuple[int, int, int, int]:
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
        if node is not body_node and ntype in (
            "method_declaration",
            "constructor_declaration",
            "class_declaration",
        ):
            continue

        next_depth = depth
        if ntype in (
            "if_statement",
            "for_statement",
            "enhanced_for_statement",
            "while_statement",
            "do_statement",
            "switch_expression",
            "try_statement",
            "try_with_resources_statement",
        ):
            if ntype == "if_statement" and node.parent is not None and node.parent.type == "if_statement":
                # else if
                next_depth = depth
            else:
                next_depth = depth + 1
                if next_depth > max_depth:
                    max_depth = next_depth

        if ntype == "if_statement":
            decisions += 1
            branches += 1
        elif ntype == "ternary_expression":
            decisions += 1
            branches += 1
        elif ntype == "switch_label":
            text = decode_text(node).strip()
            if not text.startswith("default"):
                decisions += 1
                branches += 1
        elif ntype in ("for_statement", "enhanced_for_statement", "while_statement", "do_statement"):
            decisions += 1
            loops += 1
        elif ntype == "catch_clause":
            decisions += 1
        elif ntype == "binary_expression":
            op = decode_text(node.child_by_field_name("operator"))
            if op in ("&&", "||"):
                decisions += 1

        for child in reversed(node.children):
            if child.type in ("catch_clause", "finally_clause"):
                stack.append((child, depth))
            else:
                stack.append((child, next_depth))

    return 1 + decisions, branches, loops, max_depth


def extract_java(
    root: Node,
) -> tuple[list[FunctionMetrics], list[ClassMetrics], list[ImportStatement], str | None]:
    functions: list[FunctionMetrics] = []
    classes: list[ClassMetrics] = []
    imports: list[ImportStatement] = []
    package_name: str | None = None

    stack: list[tuple[Node, list[str]]] = [(root, [])]
    while stack:
        node, class_stack = stack.pop()
        ntype = node.type

        if ntype == "package_declaration":
            for child in node.children:
                if child.type in ("scoped_identifier", "identifier"):
                    package_name = decode_text(child)
                    break
            continue

        if ntype == "import_declaration":
            text = decode_text(node)
            is_static = "static " in text
            is_wildcard = "*" in text
            mod = ""
            for child in node.children:
                if child.type in ("scoped_identifier", "identifier"):
                    mod = decode_text(child)
                    break
            if mod:
                imports.append(
                    ImportStatement(
                        module=mod,
                        kind="static_import" if is_static else "import",
                        imported_names=[],
                        line=start_line(node),
                        is_wildcard=is_wildcard,
                    )
                )
            continue

        if ntype in (
            "class_declaration",
            "interface_declaration",
            "enum_declaration",
            "record_declaration",
        ):
            cname = decode_text(node.child_by_field_name("name"))
            kind_map = {
                "class_declaration": "class",
                "interface_declaration": "interface",
                "enum_declaration": "enum",
                "record_declaration": "record",
            }
            bases: list[str] = []
            interfaces: list[str] = []
            superclass = node.child_by_field_name("superclass")
            if superclass is not None:
                for sub in superclass.children:
                    if sub.type != "extends":
                        bases.append(decode_text(sub))
            super_ifaces = node.child_by_field_name("interfaces")
            if super_ifaces is not None:
                for sub in super_ifaces.children:
                    if sub.type not in ("implements", ","):
                        interfaces.append(decode_text(sub))

            body = node.child_by_field_name("body")
            method_names: list[str] = []
            if body is not None:
                for child in body.children:
                    if child.type in ("method_declaration", "constructor_declaration"):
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
                    stack.append((child, new_cstack))
            continue

        if ntype in ("method_declaration", "constructor_declaration"):
            fname = decode_text(node.child_by_field_name("name"))
            parent_class = class_stack[-1] if class_stack else None
            qname = f"{parent_class}.{fname}" if parent_class else fname
            params = _extract_java_params(node.child_by_field_name("parameters"))
            body = node.child_by_field_name("body")
            cc, branches, loops, max_nest = _compute_java_body_metrics(body)
            s_line = start_line(node)
            e_line = end_line(node)

            functions.append(
                FunctionMetrics(
                    name=fname,
                    qualified_name=qname,
                    kind="constructor" if ntype == "constructor_declaration" else "method",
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
            continue

        for child in reversed(node.children):
            stack.append((child, class_stack))

    return functions, classes, imports, package_name
