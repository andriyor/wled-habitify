"""Show this month's days of one Habitify habit on a WLED lamp.

Top LED (last index) = day 1, days go down the lamp. Done = green, past not done = red,
today not done = pulsing amber (brighter in the evening), future days = dim white,
LEDs after the month = off.

Runs until stopped (jobs via `schedule`): refreshes the lamp every REFRESH_MINUTES (default 15)
inside LAMP_HOURS (e.g. 10-23) and switches it off once a day when the hours end, so a lamp turned on by hand at night
stays on. Config from the environment or .env in the repo root (see .env.example).
Usage: uv run wled-habitify
"""
import datetime as dt
import functools
import os
import sys
import time
from collections.abc import Callable

import schedule
from dotenv import load_dotenv

from . import days, habitify, wled


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def in_hours(spec: str, hour: int) -> bool:
    """'10-23' -> 10 <= hour < 23; '22-7' wraps past midnight; '' -> always."""
    if not spec:
        return True
    start, end = (int(h) for h in spec.split("-"))
    return start <= hour < end if start < end else hour >= start or hour < end


def show(habit_id: str, host: str) -> list[str]:
    habit = habitify.habit(habit_id)
    goal = next((g["value"] for g in habit["goals"] if g["isActive"]), 1)
    done = habitify.done_dates(habit["id"], goal)
    # LED 0 is at the bottom of the lamp: reverse so day 1 is on the top LED
    leds = days.colors(dt.date.today(), done, wled.led_count(host))[::-1]
    wled.state(host, {"on": True})
    wled.send(host, leds)
    print(f"{habit['name']}: {leds.count(days.DONE)} done, {leds.count(days.MISSED)} missed", flush=True)
    return leds


def guarded(job: Callable[[], None]) -> Callable[[], None]:
    """Log a failing job instead of stopping the scheduler; it runs again on its next turn."""
    @functools.wraps(job)
    def run() -> None:
        try:
            job()
        except Exception as e:  # network or API hiccup
            print(f"error in {job.__name__}: {e!r}", flush=True)
    return run


def main() -> None:
    load_dotenv(os.path.join(ROOT, ".env"))  # real environment variables win (override=False)
    missing = [k for k in ("HABITIFY_API_KEY", "HABITIFY_HABIT_ID", "WLED_HOST") if not os.environ.get(k)]
    if missing:
        sys.exit(f"missing in environment or .env: {', '.join(missing)}")
    habit_id, host = os.environ["HABITIFY_HABIT_ID"], os.environ["WLED_HOST"]
    hours, refresh_minutes = os.environ.get("LAMP_HOURS", ""), int(os.environ.get("REFRESH_MINUTES", "15"))
    leds: list[str] = []  # what the lamp shows now; empty while it's off

    @guarded
    def refresh() -> None:
        nonlocal leds
        if in_hours(hours, dt.datetime.now().hour):
            leds = show(habit_id, host)

    @guarded
    def off() -> None:
        nonlocal leds
        leds = []
        wled.state(host, {"on": False})
        print("LAMP_HOURS ended: lamp off", flush=True)

    schedule.every(refresh_minutes).minutes.do(refresh)
    if hours:
        start, end = hours.split("-")
        schedule.every().day.at(f"{int(start):02d}:00").do(refresh)
        # once a day, not every round: a lamp switched on by hand at night stays on
        schedule.every().day.at(f"{int(end):02d}:00").do(off)
    refresh() if in_hours(hours, dt.datetime.now().hour) else off()

    while True:
        schedule.run_pending()
        if days.TODAY in leds:  # pulse today's LED until it's done, ~20 frames/s
            now, frame = dt.datetime.now(), list(leds)
            frame[leds.index(days.TODAY)] = days.pulse(days.TODAY, time.time(), now.hour + now.minute / 60)
            guarded(lambda: wled.send(host, frame))()
            time.sleep(0.05)
        else:
            time.sleep(1)
