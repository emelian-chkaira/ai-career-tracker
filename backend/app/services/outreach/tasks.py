"""One background task (searching, checking or sending) per user. Progress lives in the API process's memory, results in
the database: a restart loses only the progress bar."""

import logging
import threading

from app.core.errors import AppError

log = logging.getLogger("outreach")
TASKS: dict[str, dict] = {}
_lock = threading.Lock()
BUSY = "A search or a sending run is already going. Stop it or wait."


def running(user_id) -> bool:
    return bool(TASKS.get(str(user_id), {}).get("running"))


def public(task: dict | None) -> dict | None:
    return {k: v for k, v in task.items() if not k.startswith("_")} if task else None


def current(user_id) -> dict | None:
    return public(TASKS.get(str(user_id)))


def stop(user_id) -> None:
    task = TASKS.get(str(user_id))
    if task and task["running"]:
        task["_stop"].set()
        task["note"] = "Stopping…"


def start(user_id, kind: str, total: int, target, *args) -> dict:
    with _lock:
        if running(user_id):
            raise AppError(409, BUSY)
        task = {"kind": kind, "running": True, "total": total, "done": 0, "current": "", "note": "", "errors": []}
        task["_stop"] = threading.Event()
        TASKS[str(user_id)] = task

    def run():
        try:
            target(task, *args)
        except Exception as e:  # a background thread must always end the task
            log.exception("outreach task failed")
            task["note"] = f"Stopped: {str(e)[:160]}"
        finally:
            task["running"], task["current"] = False, ""

    thread = threading.Thread(target=run, daemon=True)
    task["_thread"] = thread
    thread.start()
    return public(task)
