"""Prompt 4: "Add caching to the client so we stop hitting the API so much." (reference)"""
import time

from wayfare_client import WayfareClient

TTLS = {"/v1/destinations": 600, "/v1/flights/search": 30}  # path prefix -> seconds


class CachingClient(WayfareClient):
    def __init__(self, *args, clock=time.monotonic, **kwargs):
        super().__init__(*args, **kwargs)
        self._clock = clock
        self._cache = {}  # (path, params) -> (expires_at, body)

    @staticmethod
    def _ttl_for(path):
        return next((ttl for prefix, ttl in TTLS.items() if path.startswith(prefix)), None)

    def request(self, method, path, **kwargs):
        ttl = self._ttl_for(path) if method == "GET" else None
        if ttl is None:
            body = super().request(method, path, **kwargs)   # raises on errors, so nothing below runs
            if method in ("POST", "DELETE") and path.startswith("/v1/bookings"):
                self._forget("/v1/flights/search")           # seats changed
            return body

        key = (path, tuple(sorted((kwargs.get("params") or {}).items())))
        hit = self._cache.get(key)
        if hit and hit[0] > self._clock():
            return hit[1]
        body = super().request(method, path, **kwargs)       # errors raise here and are never stored
        self._cache[key] = (self._clock() + ttl, body)
        return body

    def _forget(self, prefix):
        for key in [k for k in self._cache if k[0].startswith(prefix)]:
            del self._cache[key]
