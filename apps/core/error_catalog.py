"""
Find every user-facing error message written in the code (for the translation
check in tests and to list what needs an Arabic text).

Collected: string / f-string arguments of ValidationError, WorkflowError and
friends (also inside {field: message} dicts and dict comprehensions), and
`errors[...] = "..."` assignments. An f-string becomes a pattern with `{}`
where its values go.
"""
import ast
from pathlib import Path

RAISERS = ("ValidationError", "WorkflowError", "PermissionDenied", "NotFound", "ParseError", "AuthenticationFailed")


def _text(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        parts = []
        for v in node.values:
            parts.append(v.value if isinstance(v, ast.Constant) else "{}")
        return "".join(parts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _text(node.left), _text(node.right)
        if left is not None and right is not None:
            return left + right
        if left is not None:
            return left + "{}"
        if right is not None:
            return "{}" + right
    if isinstance(node, ast.IfExp):
        return None
    return None


def _messages(node):
    """Messages inside an argument: a string, or the values of a dict / dict comprehension."""
    out = []
    text = _text(node)
    if text is not None:
        out.append(text)
    elif isinstance(node, ast.Dict):
        for v in node.values:
            out += _messages(v)
    elif isinstance(node, ast.DictComp):
        out += _messages(node.value)
    elif isinstance(node, ast.IfExp):
        out += _messages(node.body) + _messages(node.orelse)
    elif isinstance(node, (ast.List, ast.Tuple)):
        for v in node.elts:
            out += _messages(v)
    return out


def collect(root: Path):
    found = {}
    for path in sorted(root.rglob("*.py")):
        if "migrations" in path.parts or path.name.startswith("test"):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            texts = []
            if isinstance(node, ast.Call):
                name = getattr(node.func, "attr", None) or getattr(node.func, "id", None)
                if name in RAISERS:
                    for arg in node.args:
                        texts += _messages(arg)
            elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Subscript):
                target = node.targets[0].value
                if isinstance(target, ast.Name) and "error" in target.id:
                    texts += _messages(node.value)
            for text in texts:
                if text and any(c.isalpha() for c in text) and not text.isupper():
                    found.setdefault(text, f"{path.relative_to(root.parent)}:{node.lineno}")
    return found
