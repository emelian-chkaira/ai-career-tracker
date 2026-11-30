"""The layering rules of docs/ARCHITECTURE.md, checked on the source so they cannot quietly erode."""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
QUERY_BUILDERS = {"select", "text", "update", "delete", "insert", "func"}


def _trees(*parts):
    for part in parts:
        path = APP / part
        for f in sorted(path.rglob("*.py") if path.is_dir() else [path]):
            yield f.relative_to(APP).as_posix(), ast.parse(f.read_text())


def _imports(tree):
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                yield a.name, None
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                yield n.module or "", a.name


def _db_calls(tree):
    """Method calls on a database session called `db`."""
    return sorted(
        {
            n.func.attr
            for n in ast.walk(tree)
            if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and getattr(n.func.value, "id", None) == "db"
        }
    )


def test_routes_do_not_touch_the_database():
    for name, tree in _trees("api"):
        built = [what for module, what in _imports(tree) if module.startswith("sqlalchemy") and what in QUERY_BUILDERS]
        assert not built and not _db_calls(tree), (
            f"{name}: move queries to a use case or repository ({built or _db_calls(tree)})"
        )


def test_request_models_live_in_schemas():
    for name, tree in _trees("api"):
        models = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
        assert not models, f"{name}: declare {models} in app/schemas"


def test_inner_layers_know_nothing_about_the_web():
    for name, tree in _trees("usecases", "services", "repositories", "schemas", "core/errors.py"):
        bad = [
            m
            for m, _ in _imports(tree)
            if m.split(".")[0] in ("fastapi", "starlette") or m.startswith("app.api") or m == "app.core.deps"
        ]
        assert not bad, f"{name} imports {bad}: raise AppError, and keep request/response handling in app/api"


def test_repositories_never_commit():
    for name, tree in _trees("repositories"):
        assert "commit" not in _db_calls(tree), f"{name}: the use case decides when to commit"


def test_only_repositories_query_the_database():
    """Queries live in app/repositories. Loading by primary key, add, delete and commit stay with the caller: that is the
    session's unit of work. models/ declares columns, and core/db.py creates the engine."""
    query_methods = {"execute", "scalar", "scalars", "query", "exec_driver_sql"}
    for name, tree in _trees("."):
        if name.startswith(("repositories/", "models/")) or name == "core/db.py":
            continue
        built = [
            what
            for module, what in _imports(tree)
            if module.startswith("sqlalchemy") and what in QUERY_BUILDERS | {"exists", "or_", "and_"}
        ]
        calls = sorted(
            {
                f"{n.lineno}: .{n.func.attr}()"
                for n in ast.walk(tree)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in query_methods
            }
        )
        assert not built and not calls, f"{name}: move queries to app/repositories ({built or calls})"
