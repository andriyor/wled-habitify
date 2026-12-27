"""Habitify API v2: habit and its done days. Key from HABITIFY_API_KEY, sent as X-API-Key."""
import os
from typing import Any, TypedDict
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
    data: Habit = get(f"habits/{quote(habit_id)}")["data"]
    return data


def done_dates(habit_id: str, goal: float) -> set[str]:
    """ISO dates whose log value reaches the goal, across all pages of /logs."""
    dates: set[str] = set()
    offset = 0
    while True:
        page = get(f"habits/{quote(habit_id)}/logs", limit=50, offset=offset)
        dates |= {log["date"] for log in page["data"] if log["value"] >= goal}
        offset += len(page["data"])
        if not page["data"] or offset >= page["pagination"]["total"]:
            return dates
