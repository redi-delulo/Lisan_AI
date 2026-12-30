"""Find every message the server can send to users, and messages built so they can't be translated.

    python -m app.i18n.extract            # list the English texts
    python -m app.i18n.extract --problems # messages that must use tx(...)

A message is: the detail of HTTPException(...), the first argument of tx(...), or the first argument of an exception
class listed in USER_EXCEPTIONS (their text is shown to users).
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
USER_EXCEPTIONS = {"PhotoRejected", "UploadRejected", "InvalidQuestion", "AudioError"}
SECOND_ARG = {"ChildAccess"}  # ChildAccess(allowed, reason)


def _const(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _name(func: ast.AST) -> str:
    return func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""


def scan() -> tuple[dict[str, str], list[str]]:
    found: dict[str, str] = {}
    problems: list[str] = []
    for path in sorted(APP.rglob("*.py")):
        rel = path.relative_to(APP.parent)
        if path.parent.name == "i18n":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = _name(node.func)
            if name in ("tx", "say"):
                arg = node.args[0] if node.args else None
                if _const(arg) is None:
                    problems.append(f"{rel}:{node.lineno}: tx() needs a plain text template")
                else:
                    found.setdefault(_const(arg), f"{rel}:{node.lineno}")
                continue
            if name == "HTTPException":
                arg = node.args[1] if len(node.args) > 1 else next((k.value for k in node.keywords if k.arg == "detail"), None)
            elif name in USER_EXCEPTIONS:
                arg = node.args[0] if node.args else None
            elif name in SECOND_ARG:
                arg = node.args[1] if len(node.args) > 1 else None
            else:
                continue
            if arg is None:
                continue
            branches = [arg.body, arg.orelse] if isinstance(arg, ast.IfExp) else [arg]
            for arg in branches:
                _check(arg, rel, node.lineno, found, problems)
    return found, problems


def _check(arg: ast.AST, rel: Path, line: int, found: dict[str, str], problems: list[str]) -> None:
    if True:
        if True:
            node_lineno = line
            text = _const(arg)
            if text is not None:
                found.setdefault(text, f"{rel}:{node_lineno}")
            elif isinstance(arg, ast.JoinedStr) or isinstance(arg, ast.BinOp) or (isinstance(arg, ast.Call) and _name(arg.func) in ("format", "join")):
                problems.append(f"{rel}:{node_lineno}: build this message with tx(\"... {{value}} ...\", value=...)")
            elif isinstance(arg, ast.Call) and _name(arg.func) == "str":
                problems.append(f"{rel}:{node_lineno}: use message_of(error), not str(error), so the template is kept")


if __name__ == "__main__":
    texts, problems = scan()
    if "--problems" in sys.argv:
        print("\n".join(problems) or "none")
    else:
        for t, where in sorted(texts.items(), key=lambda x: x[1]):
            print(f"{where}\t{t}")
        print(f"{len(texts)} texts, {len(problems)} problems", file=sys.stderr)
