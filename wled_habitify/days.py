"""Colors for the days of a month: done, missed, today, future."""
import datetime as dt
import math

DONE, MISSED, TODAY, FUTURE, OFF = "00FF00", "FF0000", "FFA000", "202020", "000000"


def colors(today: dt.date, done: set[str], led_count: int) -> list[str]:
    """One hex color per LED, day 1 first; LEDs after the month's last day are OFF."""
    first = today.replace(day=1)
    days = ((first + dt.timedelta(days=32)).replace(day=1) - first).days
    out = []
    for day in range(1, days + 1):
        iso = today.replace(day=day).isoformat()
        out.append(DONE if iso in done else MISSED if day < today.day
                   else TODAY if day == today.day else FUTURE)
    return (out + [OFF] * led_count)[:led_count]


def pulse(color: str, seconds: float, hour: float) -> str:
    """Breathing color, 2 s period: peak 40% by day, ramping to 100% from 17:00 to 22:00."""
    peak = 0.4 + 0.6 * min(max((hour - 17) / 5, 0), 1)
    level = peak * (0.15 + 0.85 * (0.5 - 0.5 * math.cos(math.pi * seconds)))
    return "".join(f"{round(int(color[i:i + 2], 16) * level):02X}" for i in (0, 2, 4))
