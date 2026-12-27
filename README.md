# wled-habitify

Shows this month's days of one [Habitify](https://www.habitify.me/) habit on a [WLED](https://kno.wled.ge/) lamp.

Top LED = day 1, days go down the lamp:
- green: done
- red: missed
- amber: today, not done yet
- dim white: future days
- off: LEDs after the month's last day

## run

```sh
cp .env.example .env   # fill in key, habit id, lamp host
python3 wled_habitify.py
python3 wled_habitify.py --test
```

Environment variables override `.env`.

## cron

```
*/15 * * * * cd $HOME/wled-habitify && python3 wled_habitify.py >> cron.log 2>&1
```

With `LAMP_HOURS=10-23` runs before 10:00 and from 23:00 switch the lamp off instead.

- API key: Habitify app → Settings → API Credentials. Sent as `X-API-Key` to API v2.
- Habit ids: `GET https://api.habitify.me/v2/habits`.
- Colors go over WLED UDP realtime (DRGB, port 21324): the JSON per-LED `i` command didn't show on WLED 0.13.3 / ESP8266.
- The lamp keeps the colors until it's changed in the WLED app or turned off; rerun to show them again.
