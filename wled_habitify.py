#!/usr/bin/env python3
"""Show this month's days of one Habitify habit on a WLED lamp.

Top LED (last index) = day 1, days go down the lamp. Done = green, past not done = red,
today not done = pulsing amber
(brighter in the evening), future days = dim white, LEDs after the month = off.

Runs until stopped: refreshes the lamp every REFRESH_MINUTES (default 15) inside LAMP_HOURS
(e.g. 10-23) and switches it off once when the hours end, so a lamp turned on by hand at night
stays on. Config from the environment or .env (see .env.example). Usage: python3 wled_habitify.py
"""
import datetime as dt
import json
import math
import os
import socket
import sys
import time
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


def in_hours(spec, hour):
    """'10-23' -> 10 <= hour < 23; '22-7' wraps past midnight; '' -> always."""
    if not spec:
        return True
    start, end = (int(h) for h in spec.split("-"))
    return start <= hour < end if start < end else hour >= start or hour < end


def action(inside, switched_off):
    """What to do this round: 'show' inside hours, 'off' once after they end, else None."""
    return "show" if inside else None if switched_off else "off"


def wled_state(host, state):
    req = urllib.request.Request(f"http://{host}/json/state", json.dumps(state).encode(),
                                 {"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=10).read()


def colors(today, done, led_count):
    first = today.replace(day=1)
    days = ((first + dt.timedelta(days=32)).replace(day=1) - first).days
    out = []
    for day in range(1, days + 1):
        iso = today.replace(day=day).isoformat()
        out.append(DONE if iso in done else MISSED if day < today.day
                   else TODAY if day == today.day else FUTURE)
    return (out + [OFF] * led_count)[:led_count]


def pulse(color, seconds, hour):
    """Breathing color, 2 s period: peak 40% by day, ramping to 100% from 17:00 to 22:00."""
    peak = 0.4 + 0.6 * min(max((hour - 17) / 5, 0), 1)
    level = peak * (0.15 + 0.85 * (0.5 - 0.5 * math.cos(math.pi * seconds)))
    return "".join(f"{round(int(color[i:i + 2], 16) * level):02X}" for i in (0, 2, 4))


def send(host, leds):
    # JSON per-LED "i" is accepted but not shown on this lamp (0.13.3), so use UDP realtime:
    # DRGB protocol, timeout 255 = keep until the lamp is changed another way (app, JSON API)
    pkt = bytes([2, 255]) + b"".join(bytes.fromhex(c) for c in leds)
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(pkt, (host, 21324))


def show(habit_id, host):
    habit = habitify(f"habits/{urllib.parse.quote(habit_id)}")["data"]
    name = habit["name"]
    goal = next((g["value"] for g in habit["goals"] if g["isActive"]), 1)

    with urllib.request.urlopen(f"http://{host}/json/info", timeout=10) as r:
        led_count = json.load(r)["leds"]["count"]
    # LED 0 is at the bottom of the lamp: reverse so day 1 is on the top LED
    leds = colors(dt.date.today(), done_dates(habit["id"], goal), led_count)[::-1]

    wled_state(host, {"on": True})
    send(host, leds)
    print(f"{name}: {leds.count(DONE)} done, {leds.count(MISSED)} missed", flush=True)
    return leds


def wait(host, leds, hours, until):
    """Sleep until the next refresh; meanwhile pulse today's LED if it isn't done."""
    if TODAY not in leds:
        return time.sleep(max(until - time.time(), 0))
    today, frame = leds.index(TODAY), list(leds)
    while time.time() < until:
        now = dt.datetime.now()
        if not in_hours(hours, now.hour):
            return
        frame[today] = pulse(TODAY, time.time(), now.hour + now.minute / 60)
        send(host, frame)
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
                wled_state(host, {"on": False})
                switched_off = True
                print("outside LAMP_HOURS: lamp off", flush=True)
            wait(host, leds, hours, until)
        except Exception as e:  # network or API hiccup: log and retry next round
            print(f"error: {e!r}", flush=True)
            time.sleep(max(until - time.time(), 0))


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        c = colors(dt.date(2026, 2, 10), {"2026-02-03", "2026-02-10"}, 30)
        assert c[2] == DONE and c[9] == DONE and c[0] == MISSED and c[10] == FUTURE
        assert len(c) == 30 and c[28:] == [OFF, OFF]  # Feb has 28 days
        assert in_hours("", 3) and in_hours("10-23", 10) and not in_hours("10-23", 23)
        assert in_hours("22-7", 23) and in_hours("22-7", 6) and not in_hours("22-7", 12)
        assert action(True, True) == "show" and action(False, False) == "off" and action(False, True) is None
        assert pulse(TODAY, 0, 12) == "0F0A00" and pulse(TODAY, 1, 12) == "664000"  # dim/peak by day
        assert pulse(TODAY, 1, 22) == TODAY and pulse(TODAY, 1, 23) == TODAY  # full in the evening
        print("ok")
    else:
        main()
