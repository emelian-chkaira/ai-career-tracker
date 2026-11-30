# Architecture

How the code is layered, and where a change belongs. `backend/tests/test_architecture.py` enforces the backend rules.

## Backend (`backend/app`)

A request goes down these layers. Nothing calls upwards.

```
api/v1/<domain>.py     HTTP only: path, parameters, who may call, rate limits, cookies, redirects, downloads
schemas/<domain>.py    request bodies (and the job responses)
usecases/<domain>.py   what one endpoint does: rules, order of steps, commit
services/*.py          domain logic shared by use cases and the worker (search, ingest, scoring, mail, ...)
repositories/*.py      database queries
models/                SQLAlchemy tables
```

`crawler/`, `workers/` and `cvtools/` are their own subsystems; the worker uses `services/` and `models/` directly.

Rules:

- A route declares its parameters and dependencies, then calls one use case.
- Below `api/`, nothing imports FastAPI. To refuse a request, raise `AppError(status, message)` from `app/core/errors.py`; `app/main.py` turns it into `{"detail": message}`.
- Request models are declared in `schemas/`, not in routers.
- Repositories read and write rows and never commit. The use case owns the transaction.

**Repositories:** every use case queries through one. `services/` (search, ingest, maintenance and the other engines)
still query the session directly; when you rework one of those queries, consider moving it.

**Responses:** the main ones are described in `schemas/responses.py` and attached with `responses=doc(...)`, which
documents them without re-writing what is sent. `tests/test_response_contracts.py` checks real answers against them.
Many smaller endpoints are not described yet.

**Errors and logs:** `core/observability.py` gives every request an `X-Request-ID`, puts it on log lines, redacts secrets
written into a message (tracebacks are not rewritten) and turns an unexpected error into a plain 500.

### Adding an endpoint

1. Request body in `schemas/<domain>.py`.
2. Queries in `repositories/<domain>.py`.
3. The behaviour in `usecases/<domain>.py`.
4. The route in `api/v1/<domain>.py`, and a test.
5. If clients rely on the response shape, add a model to `schemas/responses.py` and a check to the contract test.

## Web (`frontend/src`)

```
features/<name>/api.ts   every server call, response type and query hook of the feature
features/<name>/*.tsx    screens and components: no direct API calls
shared/                  what several features use (API client, UI pieces, helpers)
app/                     shell and routing; pages are loaded on demand
```
