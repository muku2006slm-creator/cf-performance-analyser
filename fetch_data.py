"""
fetch_data.py
Pulls a Codeforces user's contest rating history and submission history
from the public CF API, plus the global problemset (for tag/rating
cross-referencing), and caches everything as JSON under ./data/.

No API key needed — these are all public, unauthenticated endpoints.
"""

import json
import time
from pathlib import Path

import requests

API_BASE = "https://codeforces.com/api"
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)


def _get(endpoint: str, params: dict) -> dict:
    """Hit a CF API endpoint and return the JSON result, raising on failure."""
    resp = requests.get(f"{API_BASE}/{endpoint}", params=params, timeout=15)
    resp.raise_for_status()
    payload = resp.json()
    if payload["status"] != "OK":
        raise RuntimeError(f"CF API error on {endpoint}: {payload.get('comment')}")
    return payload["result"]


def fetch_rating_history(handle: str, use_cache: bool = True) -> list[dict]:
    """
    Contest-by-contest rating changes.
    NOTE: if the handle has never played a rated contest, CF returns an
    empty list (not an error) — that's expected for newer/unrated accounts.
    """
    cache_path = DATA_DIR / f"{handle}_rating.json"
    if use_cache and cache_path.exists():
        return json.loads(cache_path.read_text())

    try:
        result = _get("user.rating", {"handle": handle})
    except requests.HTTPError:
        # CF returns 400 for handles with zero rated contests in some cases
        result = []

    cache_path.write_text(json.dumps(result))
    return result


def fetch_submissions(handle: str, use_cache: bool = True) -> list[dict]:
    """Every submission the user has ever made (verdict, problem, tags, time)."""
    cache_path = DATA_DIR / f"{handle}_submissions.json"
    if use_cache and cache_path.exists():
        return json.loads(cache_path.read_text())

    result = _get("user.status", {"handle": handle, "from": 1, "count": 10000})
    cache_path.write_text(json.dumps(result))
    return result


def fetch_problemset(use_cache: bool = True) -> list[dict]:
    """Metadata (tags, rating) for every problem on CF — shared across users, cache once."""
    cache_path = DATA_DIR / "problemset.json"
    if use_cache and cache_path.exists():
        return json.loads(cache_path.read_text())

    result = _get("problemset.problems", {})
    problems = result["problems"]
    cache_path.write_text(json.dumps(problems))
    return problems


def fetch_all(handle: str, use_cache: bool = True) -> dict:
    """Convenience wrapper: pulls everything needed for the dashboard for one handle."""
    rating = fetch_rating_history(handle, use_cache)
    time.sleep(1)  # CF asks for max ~1 request / 2 sec to be safe
    submissions = fetch_submissions(handle, use_cache)
    time.sleep(1)
    problems = fetch_problemset(use_cache)
    return {"rating": rating, "submissions": submissions, "problemset": problems}


if __name__ == "__main__":
    import sys

    h = sys.argv[1] if len(sys.argv) > 1 else "keyboard_warrior06"
    data = fetch_all(h, use_cache=False)
    print(f"Rating events: {len(data['rating'])}")
    print(f"Submissions:   {len(data['submissions'])}")
    print(f"Problemset:    {len(data['problemset'])}")
