from tree_sitter import Node

from app.schemas.code import (
    ClassMetrics,
    FunctionMetrics,
    ImportStatement,
    ParameterInfo,
)
from app.services.code_intelligence.base import decode_text, end_line, start_line


def _extract_python_params(params_node: Node | None, is_method: bool) -> list[ParameterInfo]:
    if params_node is None:
        return []

    raw_params: list[ParameterInfo] = []
    for child in params_node.children:
        ctype = child.type
        if ctype in ("(", ")", ",", "/", "*"):
            continue
        if ctype == "identifier":
            raw_params.append(ParameterInfo(name=decode_text(child)))
        elif ctype == "typed_parameter":
            name_node = None
            for sub in child.children:
                if sub.type == "identifier":
                    name_node = sub
                    break
            name = decode_text(name_node) if name_node else decode_text(child)
            ann = decode_text(child.child_by_field_name("type")) or None
            raw_params.append(ParameterInfo(name=name, annotation=ann))
        elif ctype == "default_parameter":
            name = decode_text(child.child_by_field_name("name"))
            raw_params.append(ParameterInfo(name=name, has_default=True))
        elif ctype == "typed_default_parameter":
            name = decode_text(child.child_by_field_name("name"))
            ann = decode_text(child.child_by_field_name("type")) or None
            raw_params.append(ParameterInfo(name=name, annotation=ann, has_default=True))
        elif ctype in ("list_splat_pattern", "dictionary_splat_pattern"):
            raw_params.append(ParameterInfo(name=decode_text(child)))

    if is_method and raw_params and raw_params[0].name in ("self", "cls"):
        return raw_params[1:]
    return raw_params


def _compute_python_function_body_metrics(body_node: Node | None) -> tuple[int, int, int, int]:
    """Return (cyclomatic_complexity, branch_count, loop_count, max_nesting_depth)."""
    if body_node is None:
        return 1, 0, 0, 0

    decisions = 0
    branches = 0
    loops = 0
    max_depth = 0

    # Stack items: (node, current_depth)
    stack: list[tuple[Node, int]] = [(body_node, 0)]
    while stack:
        node, depth = stack.pop()
        if depth > max_depth:
            max_depth = depth

        ntype = node.type
        # Exclude nested named functions from parent's metrics
        if ntype in ("function_definition", "class_definition") and node is not body_node:
            continue

        next_depth = depth
        if ntype in (
            "if_statement",
            "for_statement",
            "while_statement",
            "try_statement",
            "with_statement",
            "match_statement",
        ):
            next_depth = depth + 1
            if next_depth > max_depth:
                max_depth = next_depth

        # Decision points, branches, loops
        if ntype == "if_statement":
            decisions += 1
            branches += 1
        elif ntype == "elif_clause":
            decisions += 1
            branches += 1
        elif ntype == "conditional_expression":
            decisions += 1
            branches += 1
        elif ntype in ("for_statement", "while_statement"):
            decisions += 1
            loops += 1
        elif ntype == "except_clause":
            decisions += 1
        elif ntype == "case_clause":
            decisions += 1
            branches += 1
        elif ntype == "boolean_operator":
            op = decode_text(node.child_by_field_name("operator"))
            if op in ("and", "or"):
                decisions += 1
        elif ntype in ("for_in_clause", "if_clause"):
            decisions += 1

        # Push children in reverse order so traversal is left-to-right
        for child in reversed(node.children):
            # elif_clause / else_clause stay at the same depth as their parent if_statement
            if child.type in ("elif_clause", "else_clause", "except_clause", "finally_clause"):
                stack.append((child, depth))
            else:
                stack.append((child, next_depth))

    return 1 + decisions, branches, loops, max_depth


def _extract_python_import(node: Node) -> list[ImportStatement]:
    line = start_line(node)
    if node.type == "import_statement":
        results: list[ImportStatement] = []
        for child in node.children:
            if child.type == "dotted_name":
                results.append(
                    ImportStatement(
                        module=decode_text(child),
                        kind="import",
                        imported_names=[],
                        line=line,
                    )
                )
            elif child.type == "aliased_import":
                mod = decode_text(child.child_by_field_name("name"))
                alias = decode_text(child.child_by_field_name("alias")) or None
                results.append(
                    ImportStatement(
                        module=mod,
                        kind="import",
                        imported_names=[],
                        alias=alias,
                        line=line,
                    )
                )
        return results

    if node.type == "import_from_statement":
        mod_node = node.child_by_field_name("module_name")
        is_relative = False
        relative_level = 0
        module = ""

        if mod_node is not None:
            if mod_node.type == "relative_import":
                is_relative = True
                for sub in mod_node.children:
                    if sub.type == "import_prefix":
                        relative_level = decode_text(sub).count(".")
                    elif sub.type == "dotted_name":
                        module = decode_text(sub)
            else:
                module = decode_text(mod_node)

        imported_names: list[str] = []
        is_wildcard = False
        for child in node.children:
            if child is mod_node:
                continue
            if child.type == "wildcard_import":
                is_wildcard = True
                imported_names.append("*")
            elif child.type == "dotted_name":
                imported_names.append(decode_text(child))
            elif child.type == "aliased_import":
                name_node = child.child_by_field_name("name")
                if name_node is not None:
                    imported_names.append(decode_text(name_node))

        return [
            ImportStatement(
                module=module,
                kind="from_import",
                imported_names=imported_names,
                line=line,
                is_relative=is_relative,
                relative_level=relative_level,
                is_wildcard=is_wildcard,
            )
        ]

    return []


def extract_python(
    root: Node,
) -> tuple[list[FunctionMetrics], list[ClassMetrics], list[ImportStatement]]:
    functions: list[FunctionMetrics] = []
    classes: list[ClassMetrics] = []
    imports: list[ImportStatement] = []

    # Stack items: (node, class_stack, func_stack, outer_start_line_override)
    stack: list[tuple[Node, list[str], list[str], int | None]] = [(root, [], [], None)]
    while stack:
        node, class_stack, func_stack, dec_start = stack.pop()
        ntype = node.type

        if ntype in ("import_statement", "import_from_statement"):
            imports.extend(_extract_python_import(node))
            continue

        if ntype == "decorated_definition":
            d_start = start_line(node)
            definition = node.child_by_field_name("definition")
            if definition is not None:
                stack.append((definition, class_stack, func_stack, d_start))
            continue

        if ntype == "class_definition":
            cname = decode_text(node.child_by_field_name("name"))
            bases: list[str] = []
            arg_list = node.child_by_field_name("superclasses")
            if arg_list is not None:
                for sub in arg_list.children:
                    if sub.type in ("(", ")", ",", "keyword_argument"):
                        continue
                    bases.append(decode_text(sub))

            s_line = dec_start if dec_start is not None else start_line(node)
            e_line = end_line(node)

            # Collect direct method names
            method_names: list[str] = []
            body = node.child_by_field_name("body")
            if body is not None:
                for child in body.children:
                    target = child
                    if child.type == "decorated_definition":
                        target = child.child_by_field_name("definition") or child
                    if target.type == "function_definition":
                        mname = decode_text(target.child_by_field_name("name"))
                        if mname:
                            method_names.append(mname)

            classes.append(
                ClassMetrics(
                    name=cname,
                    kind="class",
                    bases=bases,
                    interfaces=[],
                    start_line=s_line,
                    end_line=e_line,
                    methods=method_names,
                    method_count=len(method_names),
                )
            )

            if body is not None:
                new_cstack = [*class_stack, cname]
                for child in reversed(body.children):
                    stack.append((child, new_cstack, func_stack, None))
            continue

        if ntype == "function_definition":
            fname = decode_text(node.child_by_field_name("name"))
            is_method = len(class_stack) > 0 and len(func_stack) == 0
            parent_class = class_stack[-1] if is_method else None

            if func_stack:
                qname = ".".join([*func_stack, fname])
            elif parent_class:
                qname = f"{parent_class}.{fname}"
            else:
                qname = fname

            s_line = dec_start if dec_start is not None else start_line(node)
            e_line = end_line(node)
            params = _extract_python_params(node.child_by_field_name("parameters"), is_method)
            body = node.child_by_field_name("body")
            cc, branches, loops, max_nest = _compute_python_function_body_metrics(body)

            functions.append(
                FunctionMetrics(
                    name=fname,
                    qualified_name=qname,
                    kind="method" if is_method else "function",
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
                    stack.append((child, class_stack, new_fstack, None))
            continue

        for child in reversed(node.children):
            stack.append((child, class_stack, func_stack, None))

    return functions, classes, imports
