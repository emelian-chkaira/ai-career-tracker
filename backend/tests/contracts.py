"""Checks each successful answer made through the test client against the shape its route documents."""

import os
import re
from functools import cache, lru_cache

from fastapi.routing import iter_route_contexts
from pydantic import TypeAdapter
from starlette.testclient import TestClient

checked: set[str] = set()  # "METHOD /path" of every operation whose answer was checked in this run


@lru_cache(maxsize=1)
def operations() -> list:
    """The API's operations, fixed paths before ones with parameters (so /me/tailor/auto is not read as a job id)."""
    from app.main import app

    ops = [
        c
        for c in iter_route_contexts(app.routes)
        if getattr(c, "include_in_schema", False) and getattr(c, "endpoint", None)
    ]
    return sorted(ops, key=lambda c: c.path.count("{"))


def success(route) -> tuple[int, dict | None]:
    """-> (the success status the route declares, what it documents for it)."""
    codes = [k for k in (route.responses or {}) if isinstance(k, int) and 200 <= k < 300]
    status = route.status_code or (codes[0] if codes else 200)
    return status, (route.responses or {}).get(status)


def documented(route) -> bool:
    status, spec = success(route)
    return (
        status == 204 or route.response_model is not None or bool(spec and (spec.get("model") or spec.get("content")))
    )


@cache
def _adapter(model) -> TypeAdapter:
    return TypeAdapter(model)


def _find(method: str, path: str):
    for route in operations():
        if method in route.methods and re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", route.path), path):
            return route
    return None


def check(method: str, response) -> None:
    route = _find(method, response.request.url.path)
    if route is None or not response.is_success:
        return
    where = f"{method} {route.path}"
    status, spec = success(route)
    assert response.status_code == status, f"{where} answered {response.status_code}, documented {status}"
    model = (spec or {}).get("model") or route.response_model
    if status == 204:
        assert not response.content, f"{where} is documented as empty"
    elif model is not None:
        _adapter(model).validate_json(response.content, strict=True)
    else:
        kinds = (spec or {}).get("content") or {}
        assert response.headers["content-type"].split(";")[0] in kinds, f"{where} sent an undocumented content type"
    checked.add(where)


def install() -> None:
    plain = TestClient.request

    def request(self, method, url, *args, **kwargs):
        response = plain(self, method, url, *args, **kwargs)
        if str(response.request.url.host) == "testserver":
            check(str(method).upper(), response)
        return response

    TestClient.request = request
    report = os.environ.get("CONTRACT_REPORT")
    if report:
        import atexit

        def write():
            all_ops = {f"{m} {c.path}" for c in operations() for m in c.methods}
            with open(report, "w") as out:
                out.write("\n".join(sorted(all_ops - checked)))

        atexit.register(write)
