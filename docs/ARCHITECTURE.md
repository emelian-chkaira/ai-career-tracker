# Architecture

How the code is layered, and where a change belongs. `backend/tests/test_architecture.py` enforces the backend rules.

## Backend (`backend/app`)

A request goes down these layers. Nothing calls upwards.

```
api/v1/<domain>.py     HTTP only: path, parameters, who may call, rate limits, cookies, redirects, downloads
schemas/               request bodies and response shapes
usecases/<domain>.py   what one endpoint does: rules, order of steps, commit
services/*.py          domain logic shared by use cases and the worker (search, ingest, scoring, mail, ...)
repositories/*.py      every database query
models/                SQLAlchemy tables
```

`crawler/`, `workers/` and `cvtools/` are their own subsystems; the worker calls `services/` and `repositories/`.

Rules:

- A route declares its parameters and dependencies, then calls one use case.
- Below `api/`, nothing imports FastAPI. To refuse a request, raise `AppError(status, message)` from `app/core/errors.py`; `app/main.py` turns it into `{"detail": message}`.
- Request models are declared in `schemas/`, not in routers.
- Only `repositories/` queries the database (`select`, `update`, `delete`, SQL text). The caller may load by primary key,
  `add` and `delete` an object, and it owns the transaction: repositories never commit.

**Responses:** every operation documents what it answers on success. The shapes are in `schemas/responses.py` and
`schemas/responses_admin.py`, attached with `responses=doc(...)`, which documents them without re-writing what is sent.
They cannot drift: `tests/contracts.py` checks every successful answer made by any test, strictly, and
`tests/test_response_contracts.py` fails when an operation has no documented answer. Content that is the user's own
free-form document (a CV, a report, search parameters) is described only as an object.

**Errors and logs:** `core/observability.py` gives every request an `X-Request-ID`, puts it on log lines, redacts secrets
written into a message (tracebacks are not rewritten) and turns an unexpected error into a plain 500.

### Adding an endpoint

1. Request body in `schemas/<domain>.py`.
2. Queries in `repositories/<domain>.py`.
3. The behaviour in `usecases/<domain>.py`.
4. The route in `api/v1/<domain>.py`, and a test.
5. The response model in `schemas/responses.py` (or `responses_admin.py`), attached to the route.

## Web (`frontend/src`)

```
features/<name>/api.ts   every server call, response type and query hook of the feature
features/<name>/*.tsx    screens and components: no direct API calls
shared/                  what several features use (API client, UI pieces, helpers)
app/                     shell and routing; pages are loaded on demand
```
