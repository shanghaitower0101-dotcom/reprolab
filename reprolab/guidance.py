"""Source-only trial suggestions. Never import the inspected module."""

import ast
from pathlib import PurePosixPath


def relative_access(call: ast.Call, paths: set[str], modules: set[str], builtin: bool) -> bool:
    func = call.func
    if builtin and isinstance(func, ast.Name) and func.id == "open":
        arg = call.args[0] if call.args else next(
            (kw.value for kw in call.keywords if kw.arg == "file"), None
        )
    elif (isinstance(func, ast.Attribute)
          and func.attr in {"open", "read_text", "read_bytes", "write_text", "write_bytes"}
          and isinstance(func.value, ast.Call)):
        constructor = func.value
        name = constructor.func
        if isinstance(name, ast.Name):
            if name.id not in paths:
                return False
        elif not (isinstance(name, ast.Attribute) and name.attr == "Path"
                  and isinstance(name.value, ast.Name) and name.value.id in modules):
            return False
        if not constructor.args or not all(
            isinstance(a, ast.Constant) and isinstance(a.value, str) for a in constructor.args
        ):
            return False
        return not PurePosixPath(*(a.value for a in constructor.args)).is_absolute()
    else:
        return False
    return (isinstance(arg, ast.Constant) and isinstance(arg.value, str)
            and bool(arg.value) and not PurePosixPath(arg.value).is_absolute())


def analyze(source: str, filename: str) -> dict:
    result = {"source": filename, "status": "parsed", "hints": []}
    try:
        tree = ast.parse(source, filename=filename)
    except (SyntaxError, RecursionError) as exc:
        result.update(status="parse_error", error={
            "rule_id": "AST002", "line": getattr(exc, "lineno", None),
            "message": getattr(exc, "msg", str(exc)),
        })
        return result

    paths, modules, shadowed = set(), set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                target = paths if (not node.level and node.module == "pathlib"
                                   and alias.name == "Path") else shadowed
                target.add(alias.asname or alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                target = modules if alias.name == "pathlib" else shadowed
                target.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            shadowed.add(node.name)
        elif isinstance(node, ast.arg):
            shadowed.add(node.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            shadowed.add(node.id)

    calls = sorted((n for n in ast.walk(tree) if isinstance(n, ast.Call)),
                   key=lambda n: (n.lineno, n.col_offset))
    for call in calls:
        if relative_access(call, paths - shadowed, modules - shadowed, "open" not in shadowed):
            result["hints"].append({
                "rule_id": "AST001", "line": call.lineno, "trial": "cwd",
                "observation": "File access uses a relative literal path.",
                "suggestion": "Repeat from another directory using an absolute script path.",
            })
    return result
