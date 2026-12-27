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

## run on a schedule

The script runs until stopped. Inside `LAMP_HOURS` (e.g. `10-23`) it refreshes every
`REFRESH_MINUTES`; when the hours end it switches the lamp off once, so turning it on by
hand at night sticks until the next morning.

systemd user service (`~/.config/systemd/user/wled-habitify.service`):

```ini
[Unit]
Description=Habitify habit month on a WLED lamp
After=network-online.target

[Service]
WorkingDirectory=%h/wled-habitify
ExecStart=/usr/bin/python3 wled_habitify.py
Restart=always
RestartSec=60

[Install]
WantedBy=default.target
```

```sh
systemctl --user enable --now wled-habitify
loginctl enable-linger $USER   # keep it running without a login session
journalctl --user -u wled-habitify -f
```
