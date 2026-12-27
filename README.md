# wled-habitify

Shows this month's days of one [Habitify](https://www.habitify.me/) habit on a [WLED](https://kno.wled.ge/) lamp.

Top LED = day 1, days go down the lamp:
- green: done
- red: missed
- pulsing amber: today, not done yet (brighter in the evening)
- dim white: future days
- off: LEDs after the month's last day

## run

```sh
cp .env.example .env   # fill in key, habit id, lamp host
uv run wled-habitify
uv run python -m unittest
uv run mypy             # strict type check
```

Environment variables override `.env`.

## run on a schedule

The script runs until stopped. Inside `LAMP_HOURS` (e.g. `10-23`) it refreshes every
`REFRESH_MINUTES`; when the hours end it switches the lamp off once, so turning it on by
hand at night sticks until the next morning.

systemd user service, [`wled-habitify.service`](wled-habitify.service):

```sh
uv sync --no-dev
cp wled-habitify.service ~/.config/systemd/user/   # expects uv in ~/.local/bin
systemctl --user enable --now wled-habitify
loginctl enable-linger $USER   # keep it running without a login session
journalctl --user -u wled-habitify -f
```

## files

```
wled_habitify/
  __main__.py     python -m wled_habitify
  app.py          config, LAMP_HOURS, refresh loop
  habitify.py     Habitify API v2: habit, done days
  wled.py         lamp on/off, LED count, UDP frames (reversed: LED 0 is at the bottom)
  days.py         day colors and the pulse curve
tests/            uv run python -m unittest
pyproject.toml, uv.lock   dependencies (requests, python-dotenv; dev: mypy, types-requests)
wled-habitify.service   systemd user service
.env.example
```

## technical decisions

- **`requests`, `python-dotenv` + uv**: `requests` for HTTP (retries on the lamp: the ESP8266 now and then drops a connection), uv for the virtualenv and the lockfile, so the Pi runs exactly the locked versions with `uv run --frozen`. `python-dotenv` reads `.env` (quotes, comments, `export`). The schedule is a plain loop.
- **Habitify API v2 with `X-API-Key`**: keys from the app (Settings → API Credentials) start with `hb_` and only work on v2; the legacy API wants `Authorization` and rejects them. Python's `urllib` default `User-Agent` got 403; `requests`' default works.
- **Done days from `/v2/habits/{id}/logs`**: it has no date filter and returns at most 100 logs per page, newest first, so paging stops at the first log before this month: usually one request. The journal endpoint (`/v2/habits/journal?date=`) answers one day per call, and returns `inprogress`, not missed, for past days that weren't done. A day counts as done when a log's value reaches the active goal.
- **Habit id, not name**: renaming a habit in Habitify doesn't break the config. Ids: `GET /v2/habits`.
- **Colors over UDP realtime (DRGB, port 21324)**: on WLED 0.13.3 / ESP8266 the JSON per-LED command (`seg.i`) is accepted but nothing lights. UDP with timeout 255 keeps the colors until the lamp is changed from the WLED app or API, and draws over all segments, so the lamp's own segments stay untouched.
- **Pulse drawn by the app**: UDP realtime shows still frames only, so while today isn't done the loop re-sends the frame ~20 times a second with today's LED breathing (2 s period, peak 40% by day, rising to 100% from 17:00 to 22:00). The ESP8266 handles that rate; other LEDs don't change.
- **No WLED client library**: [python-wled](https://pypi.org/project/wled/) wraps the JSON API and WebSocket, not UDP realtime, so the frame code would stay; it would replace only on/off and the LED count (about 4 lines) and is asyncio-only. Worth it if the app needs presets, segments, effects or live lamp state.
- **Reversed LED order**: on this lamp LED 0 is at the bottom, so the list is reversed to put day 1 on top.
- **Long-running loop, not cron**: the app owns the schedule. It refreshes inside `LAMP_HOURS` and switches the lamp off once when they end (rounds also end on the hour, so the switch is on time); cron sending "off" every run would turn the lamp off again within 15 minutes after you switch it on at night. Network or API errors are logged and retried next round; systemd restarts the process if it dies.
- **Config in `.env`, environment wins**: secrets and lamp address stay out of git; `.env.example` lists the keys.
- **Typed, mypy strict**: every function is annotated; the Habitify fields the app reads are `TypedDict`s (`Habit`, `Goal`), raw JSON stays `Any` only inside `habitify.get`. mypy and `types-requests` are dev dependencies, so the Pi runs `--no-dev`.
- **`unittest`, no test dependency (no pytest)**: `uv run python -m unittest` checks month length, colors, hour ranges (including ones past midnight) and the off-once decision.

## todo

- [ ] more than one habit: switch which one is shown (button on the lamp, or rotate through ids)
- [x] today not done: pulse amber, brighter in the evening, instead of a steady color
- [ ] month grid layout (7 days × 6 weeks) for an LED matrix, not just one strip
- [ ] colors and brightness in `.env` instead of constants in the code
- [ ] leave the lamp alone when someone picked another scene in the WLED app during `LAMP_HOURS`
- [ ] refresh right after marking a habit done (Habitify webhook, if the API gets one) instead of waiting up to 15 minutes
- [ ] single binary (e.g. Go) for devices without Python and uv
