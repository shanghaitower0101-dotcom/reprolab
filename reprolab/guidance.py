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


class Scope(ast.NodeVisitor):
    """Collect bindings before resolving calls, skipping nested scope bodies."""

    def __init__(self, node):
        self.bindings = {}
        self.calls = []
        self.children = []
        self.body = node.body if isinstance(node.body, list) else [node.body]
        self.wildcard = False
        if hasattr(node, "args"):
            args = node.args
            for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg):
                if arg:
                    self.bind(arg.arg)
        for stmt in self.body:
            self.visit(stmt)

    def bind(self, name, kind=None, line=0):
        # Multiple definitions or conditional imports are ambiguous.
        self.bindings[name] = (kind, line) if name not in self.bindings else (None, 0)

    def visit_Import(self, node):
        for alias in node.names:
            kind = "module" if node in self.body and alias.name == "pathlib" else None
            self.bind(alias.asname or alias.name.split(".")[0], kind, node.lineno)

    def visit_ImportFrom(self, node):
        for alias in node.names:
            if alias.name == "*":
                self.wildcard = True
            path = (node in self.body and not node.level and node.module == "pathlib"
                    and alias.name == "Path")
            self.bind(alias.asname or alias.name, "path" if path else None, node.lineno)

    def visit_Name(self, node):
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self.bind(node.id)

    def visit_Global(self, node):
        for name in node.names:
            self.bind(name)

    visit_Nonlocal = visit_Global

    def visit_ExceptHandler(self, node):
        if node.name:
            self.bind(node.name)
        self.generic_visit(node)

    def visit_Match(self, node):
        for part in ast.walk(node):
            if isinstance(part, (ast.MatchAs, ast.MatchStar)) and part.name:
                self.bind(part.name)
            if isinstance(part, ast.MatchMapping) and part.rest:
                self.bind(part.rest)
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        self.bind(node.name)
        self.children.append(node)
        for expr in node.decorator_list:
            self.visit(expr)
        if hasattr(node, "args"):
            self.visit(node.args)

    visit_AsyncFunctionDef = visit_ClassDef = visit_FunctionDef

    def visit_Lambda(self, node):
        self.visit(node.args)
        self.children.append(node)

    def visit_ListComp(self, node):
        # Comprehensions have their own bindings, except assignment expressions.
        for part in ast.walk(node):
            if isinstance(part, ast.NamedExpr):
                self.visit(part.target)

    visit_SetComp = visit_DictComp = visit_GeneratorExp = visit_ListComp

    def visit_Call(self, node):
        self.calls.append(node)
        self.generic_visit(node)


def candidates(node, inherited):
    scope = Scope(node)
    if scope.wildcard:
        return
    names = inherited | scope.bindings
    for call in scope.calls:
        paths = {n for n, (kind, line) in names.items() if kind == "path" and line <= call.lineno}
        modules = {n for n, (kind, line) in names.items() if kind == "module" and line <= call.lineno}
        if relative_access(call, paths, modules, "open" not in names):
            yield call
    # A method closes over the enclosing function/module, not the class namespace.
    for child in scope.children:
        yield from candidates(child, inherited if isinstance(node, ast.ClassDef) else names)


def analyze(source: str, filename: str) -> dict:
    result = {"source": filename, "status": "parsed", "hints": []}
    try:
        tree = ast.parse(source, filename=filename)
        calls = sorted(candidates(tree, {}), key=lambda n: (n.lineno, n.col_offset))
    except (SyntaxError, RecursionError) as exc:
        result.update(status="parse_error", error={
            "rule_id": "AST002", "line": getattr(exc, "lineno", None),
            "message": getattr(exc, "msg", str(exc)),
        })
        return result

    for call in calls:
        result["hints"].append({
            "rule_id": "AST001", "line": call.lineno, "trial": "cwd",
            "observation": "File access uses a relative literal path.",
            "suggestion": "Repeat from another directory using an absolute script path.",
        })
    return result
