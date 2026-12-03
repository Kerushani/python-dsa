"""Asks a model for activity suggestions. The model returns JSON, sometimes wrapped in prose
or ```json fences, e.g.  'Here you go:\n{"suggestions": [{"name": ..., "tags": {...}}]}'"""
import hashlib
import json
import time
from typing import Dict, List, Protocol


class ModelClient(Protocol):
    def complete(self, prompt: str) -> str: ...


class SuggestionError(Exception):
    pass


_cache: Dict[str, List[dict]] = {}


def _cache_key(prompt: str) -> str:
    return hashlib.sha256(prompt.encode()).hexdigest()


def extract_json(raw: str) -> dict:
    """Pull the outermost JSON object out of a model response."""
    start = raw.find("{")
    end = raw.find("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in model output")
    return json.loads(raw[start : end + 1])


def suggest_activities(client: ModelClient, city: str, max_retries: int = 3) -> List[dict]:
    """Return the model's suggestions for `city`. Retries on bad output, with backoff, up to
    `max_retries` attempts total, then raises SuggestionError. Results are cached per prompt."""
    prompt = f"Suggest 3 activities in {city}. Respond with JSON: {{\"suggestions\": [...]}}"
    key = _cache_key(prompt)
    if key in _cache:
        return _cache[key]

    attempt = 0
    while attempt < max_retries:
        try:
            data = extract_json(client.complete(prompt))
            suggestions = data["suggestions"]
            _cache[key] = suggestions
            return suggestions
        except (ValueError, KeyError):
            time.sleep(0.01 * (2 ** attempt))
    raise SuggestionError(f"model failed after {max_retries} attempts")
