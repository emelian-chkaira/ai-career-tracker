"""What the /about endpoints do. No web framework here: routes call these."""

from app import version as v


def version():
    log = v.changelog()
    cur = next((e for e in log if e["version"] == v.__version__), None)
    return {"version": v.__version__, "released": (cur or {}).get("date", ""), "changelog": log}
