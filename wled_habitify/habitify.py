"""Habitify API v2: habit and its done days. Key from HABITIFY_API_KEY, sent as X-API-Key."""
import datetime as dt
import os
from typing import Any, TypedDict, cast
from urllib.parse import quote

import requests

API = "https://api.habitify.me/v2"


class Goal(TypedDict):
    value: float
    isActive: bool


class Habit(TypedDict):
    """The fields of GET /habits/{id} this app uses."""
    id: str
    name: str
    goals: list[Goal]


def get(path: str, **params: str | int) -> Any:
    r = requests.get(f"{API}/{path}", params=params, timeout=15,
                     headers={"X-API-Key": os.environ["HABITIFY_API_KEY"]})
    r.raise_for_status()
    return r.json()


def habit(habit_id: str) -> Habit:
    return cast(Habit, get(f"habits/{quote(habit_id)}")["data"])


def done_dates(habit: Habit, since: dt.date) -> set[str]:
    """ISO dates from `since` on whose log value reaches the habit's active goal."""
    goal = next((g["value"] for g in habit["goals"] if g["isActive"]), 1)
    dates: set[str] = set()
    offset = 0
    while True:  # /logs has no date filter and at most 100 per page, newest first
        page = get(f"habits/{quote(habit['id'])}/logs", limit=100, offset=offset)["data"]
        dates |= {log["date"] for log in page if log["value"] >= goal and log["date"] >= since.isoformat()}
        offset += len(page)
        if len(page) < 100 or page[-1]["date"] < since.isoformat():
            return dates
