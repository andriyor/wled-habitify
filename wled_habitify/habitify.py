"""Habitify API v2: habit and its done days. Key from HABITIFY_API_KEY, sent as X-API-Key."""
import json
import os
import urllib.parse
import urllib.request

API = "https://api.habitify.me/v2"


def get(path, **params):
    url = f"{API}/{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    req = urllib.request.Request(url, headers={
        "X-API-Key": os.environ["HABITIFY_API_KEY"],
        "User-Agent": "curl/8",  # default Python-urllib agent gets 403
    })
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def habit(habit_id):
    return get(f"habits/{urllib.parse.quote(habit_id)}")["data"]


def done_dates(habit_id, goal):
    """ISO dates whose log value reaches the goal, across all pages of /logs."""
    dates, offset = set(), 0
    while True:
        page = get(f"habits/{urllib.parse.quote(habit_id)}/logs", limit=50, offset=offset)
        dates |= {log["date"] for log in page["data"] if log["value"] >= goal}
        offset += len(page["data"])
        if not page["data"] or offset >= page["pagination"]["total"]:
            return dates
