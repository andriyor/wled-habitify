"""Habitify API v2: habit and its done days. Key from HABITIFY_API_KEY, sent as X-API-Key."""
import os
from urllib.parse import quote

import requests

API = "https://api.habitify.me/v2"


def get(path, **params):
    r = requests.get(f"{API}/{path}", params=params, timeout=15,
                     headers={"X-API-Key": os.environ["HABITIFY_API_KEY"]})
    r.raise_for_status()
    return r.json()


def habit(habit_id):
    return get(f"habits/{quote(habit_id)}")["data"]


def done_dates(habit_id, goal):
    """ISO dates whose log value reaches the goal, across all pages of /logs."""
    dates, offset = set(), 0
    while True:
        page = get(f"habits/{quote(habit_id)}/logs", limit=50, offset=offset)
        dates |= {log["date"] for log in page["data"] if log["value"] >= goal}
        offset += len(page["data"])
        if not page["data"] or offset >= page["pagination"]["total"]:
            return dates
