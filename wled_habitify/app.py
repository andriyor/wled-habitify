"""Refresh loop: show the habit's month inside LAMP_HOURS, switch the lamp off once after.

Usage: uv run wled-habitify (config: .env, see .env.example and README)
"""
import datetime as dt
import os
import sys
import time
from typing import Literal

from dotenv import load_dotenv

from . import days, habitify, wled


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def in_hours(spec: str, hour: int) -> bool:
    """'10-23' -> 10 <= hour < 23; '22-7' wraps past midnight; '' -> always."""
    if not spec:
        return True
    start, end = (int(h) for h in spec.split("-"))
    return start <= hour < end if start < end else hour >= start or hour < end


def action(inside: bool, switched_off: bool) -> Literal["show", "off"] | None:
    """What to do this round: 'show' inside hours, 'off' once after they end, else None."""
    return "show" if inside else None if switched_off else "off"


def show(habit_id: str, host: str) -> list[str]:
    habit, today = habitify.habit(habit_id), dt.date.today()
    leds = days.colors(today, habitify.done_dates(habit, today.replace(day=1)), wled.led_count(host))
    wled.state(host, {"on": True})
    wled.send(host, leds)
    print(f"{habit['name']}: {leds.count(days.DONE)} done, {leds.count(days.MISSED)} missed", flush=True)
    return leds


def wait(host: str, leds: list[str], hours: str, until: float) -> None:
    """Sleep until the next refresh; meanwhile pulse today's LED if it isn't done."""
    if days.TODAY not in leds:
        time.sleep(max(until - time.time(), 0))
        return
    today, frame = leds.index(days.TODAY), list(leds)
    while time.time() < until:
        now = dt.datetime.now()
        if not in_hours(hours, now.hour):
            return
        frame[today] = days.pulse(days.TODAY, time.time(), now.hour + now.minute / 60)
        wled.send(host, frame)
        time.sleep(0.05)  # ~20 frames/s


def main() -> None:
    load_dotenv(os.path.join(ROOT, ".env"))  # real environment variables win (override=False)
    missing = [k for k in ("HABITIFY_API_KEY", "HABITIFY_HABIT_ID", "WLED_HOST") if not os.environ.get(k)]
    if missing:
        sys.exit(f"missing in environment or .env: {', '.join(missing)}")
    habit_id, host = os.environ["HABITIFY_HABIT_ID"], os.environ["WLED_HOST"]
    hours, refresh = os.environ.get("LAMP_HOURS", ""), float(os.environ.get("REFRESH_MINUTES", "15"))
    switched_off = False
    while True:
        # end the round at the next full hour too, so LAMP_HOURS edges are on time
        next_hour = dt.datetime.now().replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1)
        until = min(time.time() + refresh * 60, next_hour.timestamp())
        leds: list[str] = []
        try:
            todo = action(in_hours(hours, dt.datetime.now().hour), switched_off)
            if todo == "show":
                leds = show(habit_id, host)
                switched_off = False
            elif todo == "off":
                wled.state(host, {"on": False})
                switched_off = True
                print("outside LAMP_HOURS: lamp off", flush=True)
            wait(host, leds, hours, until)
        except Exception as e:  # network or API hiccup: log and retry next round
            print(f"error: {e!r}", flush=True)
            time.sleep(max(until - time.time(), 0))

