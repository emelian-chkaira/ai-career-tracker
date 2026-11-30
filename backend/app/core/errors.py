"""The application's own error. Services and use cases raise it; app/main.py turns it into the HTTP answer."""
from http import HTTPStatus


class AppError(Exception):
    def __init__(self, status_code: int, detail=None, headers: dict | None = None):
        self.status_code, self.headers = status_code, headers
        self.detail = HTTPStatus(status_code).phrase if detail is None else detail
        super().__init__(status_code, self.detail)

    def __str__(self) -> str:           # background tasks store str(error): "400: what went wrong"
        return f"{self.status_code}: {self.detail}"
