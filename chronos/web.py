"""The browser page: python -m chronos serve (127.0.0.1 only, read-only)."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable

from .render import heatmap_svg
from .web_base import App, HttpError

STATIC = Path(__file__).resolve().parent / "static"
DEFAULT_PORT = 8747
CACHE_SECONDS = 60
RANGES = (30, 90, 182, 365)
SPANS = ("week", "month", "30", "90")    # the page's "against the period before" choices


class Cache:
    """Reading every repository takes a moment: keep the result for a minute per key (range or span)."""

    def __init__(self, build: Callable[[int], dict]):
        self.build = build
        self.lock = threading.Lock()
        self.items: dict = {}

    def get(self, days, force: bool = False) -> dict:
        with self.lock:
            hit = self.items.get(days)
            if hit and not force and time.monotonic() - hit[0] < CACHE_SECONDS:
                return hit[1]
            value = self.build(days)
            self.items[days] = (time.monotonic(), value)
            return value


def _days(query: dict) -> int:
    try:
        n = int(query.get("days", "365"))
    except ValueError:
        return 365
    return n if n in RANGES else 365


def create_app(cache: Cache, compare: Cache | None = None) -> App:
    app = App(STATIC)

    @app.get("/api/compare")
    def compare_periods(query):
        span = query.get("span", "week")
        if compare is None:
            raise HttpError(404, "not available")
        if span not in SPANS:
            raise HttpError(400, f"span must be one of {', '.join(SPANS)}")
        return compare.get(span)

    @app.get("/api/stats")
    def stats(query):
        return cache.get(_days(query))

    @app.get("/api/heatmap.svg")
    def heatmap(query):
        return heatmap_svg(cache.get(_days(query))).encode(), "image/svg+xml", {}

    @app.post("/api/refresh")
    def refresh(body):
        days = body.get("days") if isinstance(body, dict) else None
        return cache.get(days if days in RANGES else 365, force=True)

    return app


def serve(cache: Cache, port: int = DEFAULT_PORT, compare: Cache | None = None) -> None:
    create_app(cache, compare).serve(port, "Chronos")
