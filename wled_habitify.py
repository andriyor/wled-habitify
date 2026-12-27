#!/usr/bin/env python3
"""Show this month's days of one Habitify habit on a WLED lamp.

Top LED (last index) = day 1, days go down the lamp. Done = green, past not done = red,
today not done = pulsing amber (brighter in the evening), future days = dim white,
LEDs after the month = off.

Runs until stopped: refreshes the lamp every REFRESH_MINUTES (default 15) inside LAMP_HOURS
(e.g. 10-23) and switches it off once when the hours end, so a lamp turned on by hand at night
stays on. Config from the environment or .env (see .env.example). Usage: python3 wled_habitify.py
"""
import datetime as dt
import os
import sys
import time

import days
import habitify
import wled


def load_dotenv(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")):
    """KEY=value lines; real environment variables win."""
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def in_hours(spec, hour):
    """'10-23' -> 10 <= hour < 23; '22-7' wraps past midnight; '' -> always."""
    if not spec:
        return True
    start, end = (int(h) for h in spec.split("-"))
    return start <= hour < end if start < end else hour >= start or hour < end


def action(inside, switched_off):
    """What to do this round: 'show' inside hours, 'off' once after they end, else None."""
    return "show" if inside else None if switched_off else "off"


def show(habit_id, host):
    habit = habitify.habit(habit_id)
    goal = next((g["value"] for g in habit["goals"] if g["isActive"]), 1)
    done = habitify.done_dates(habit["id"], goal)
    # LED 0 is at the bottom of the lamp: reverse so day 1 is on the top LED
    leds = days.colors(dt.date.today(), done, wled.led_count(host))[::-1]
    wled.state(host, {"on": True})
    wled.send(host, leds)
    print(f"{habit['name']}: {leds.count(days.DONE)} done, {leds.count(days.MISSED)} missed", flush=True)
    return leds


def wait(host, leds, hours, until):
    """Sleep until the next refresh; meanwhile pulse today's LED if it isn't done."""
    if days.TODAY not in leds:
        return time.sleep(max(until - time.time(), 0))
    today, frame = leds.index(days.TODAY), list(leds)
    while time.time() < until:
        now = dt.datetime.now()
        if not in_hours(hours, now.hour):
            return
        frame[today] = days.pulse(days.TODAY, time.time(), now.hour + now.minute / 60)
        wled.send(host, frame)
        time.sleep(0.05)  # ~20 frames/s


def main():
    load_dotenv()
    missing = [k for k in ("HABITIFY_API_KEY", "HABITIFY_HABIT_ID", "WLED_HOST") if not os.environ.get(k)]
    if missing:
        sys.exit(f"missing in environment or .env: {', '.join(missing)}")
    habit_id, host = os.environ["HABITIFY_HABIT_ID"], os.environ["WLED_HOST"]
    hours, refresh = os.environ.get("LAMP_HOURS", ""), float(os.environ.get("REFRESH_MINUTES", "15"))
    switched_off = False
    while True:
        until, leds = time.time() + refresh * 60, []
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


if __name__ == "__main__":
    main()
