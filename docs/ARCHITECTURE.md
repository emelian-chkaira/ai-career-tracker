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

**Where repositories exist today:** pipeline, saved searches, notifications, mail and job reads (the `me`, `mail` and `jobs`
use cases query only through them). The other use cases and the services still query the session directly. When you change one
of those queries in a larger way, move it into a repository.

**Not done yet:** most endpoints still return plain dictionaries without a `response_model`, so the OpenAPI document does not
describe their responses.

### Adding an endpoint

1. Request body in `schemas/<domain>.py`.
2. Queries in `repositories/<domain>.py`.
3. The behaviour in `usecases/<domain>.py`.
4. The route in `api/v1/<domain>.py`, and a test.

## Web (`frontend/src`)

```
features/<name>/api.ts   every server call, response type and query hook of the feature
features/<name>/*.tsx    screens and components: no direct API calls
shared/                  what several features use (API client, UI pieces, helpers)
app/                     shell and routing; pages are loaded on demand
```
