#!/usr/bin/env python3
"""Show this month's days of one Habitify habit on a WLED lamp.

Top LED (last index) = day 1, days go down the lamp. Done = green, past not done = red,
today not done = amber,
future days = dim white, LEDs after the month = off.

Config: HABITIFY_API_KEY, HABITIFY_HABIT_ID, WLED_HOST from the environment or .env
(see .env.example). Usage: python3 wled_habitify.py
"""
import datetime as dt
import json
import os
import socket
import sys
import urllib.parse
import urllib.request

HABITIFY = "https://api.habitify.me/v2"
DONE, MISSED, TODAY, FUTURE, OFF = "00FF00", "FF0000", "FFA000", "202020", "000000"


def load_dotenv(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")):
    """KEY=value lines; real environment variables win."""
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def habitify(path, **params):
    url = f"{HABITIFY}/{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    req = urllib.request.Request(url, headers={
        "X-API-Key": os.environ["HABITIFY_API_KEY"],
        "User-Agent": "curl/8",  # default Python-urllib agent gets 403
    })
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def done_dates(habit_id, goal):
    dates, offset = set(), 0
    while True:
        page = habitify(f"habits/{urllib.parse.quote(habit_id)}/logs", limit=50, offset=offset)
        dates |= {log["date"] for log in page["data"] if log["value"] >= goal}
        offset += len(page["data"])
        if not page["data"] or offset >= page["pagination"]["total"]:
            return dates


def colors(today, done, led_count):
    first = today.replace(day=1)
    days = ((first + dt.timedelta(days=32)).replace(day=1) - first).days
    out = []
    for day in range(1, days + 1):
        iso = today.replace(day=day).isoformat()
        out.append(DONE if iso in done else MISSED if day < today.day
                   else TODAY if day == today.day else FUTURE)
    return (out + [OFF] * led_count)[:led_count]


def main():
    load_dotenv()
    missing = [k for k in ("HABITIFY_API_KEY", "HABITIFY_HABIT_ID", "WLED_HOST") if not os.environ.get(k)]
    if missing:
        sys.exit(f"missing in environment or .env: {', '.join(missing)}")
    habit_id, host = os.environ["HABITIFY_HABIT_ID"], os.environ["WLED_HOST"]
    habit = habitify(f"habits/{urllib.parse.quote(habit_id)}")["data"]
    name = habit["name"]
    goal = next((g["value"] for g in habit["goals"] if g["isActive"]), 1)

    with urllib.request.urlopen(f"http://{host}/json/info", timeout=10) as r:
        led_count = json.load(r)["leds"]["count"]
    # LED 0 is at the bottom of the lamp: reverse so day 1 is on the top LED
    leds = colors(dt.date.today(), done_dates(habit["id"], goal), led_count)[::-1]

    req = urllib.request.Request(f"http://{host}/json/state", b'{"on":true}', {"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=10).read()
    # JSON per-LED "i" is accepted but not shown on this lamp (0.13.3), so use UDP realtime:
    # DRGB protocol, timeout 255 = keep until the lamp is changed another way (app, JSON API)
    pkt = bytes([2, 255]) + b"".join(bytes.fromhex(c) for c in leds)
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(pkt, (host, 21324))
    print(f"{name}: {leds.count(DONE)} done, {leds.count(MISSED)} missed")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        c = colors(dt.date(2026, 2, 10), {"2026-02-03", "2026-02-10"}, 30)
        assert c[2] == DONE and c[9] == DONE and c[0] == MISSED and c[10] == FUTURE
        assert len(c) == 30 and c[28:] == [OFF, OFF]  # Feb has 28 days
        print("ok")
    else:
        main()
