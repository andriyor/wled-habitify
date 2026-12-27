"""WLED lamp: on/off over the JSON API, LED colors over UDP realtime."""
import socket
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

# the ESP8266 now and then drops a connection: retry instead of waiting for the next round
# (POST too: switching on/off is idempotent)
http = requests.Session()
http.mount("http://", HTTPAdapter(max_retries=Retry(total=3, backoff_factor=0.5, allowed_methods=None)))


def state(host: str, state: dict[str, Any]) -> None:
    http.post(f"http://{host}/json/state", json=state, timeout=10).raise_for_status()


def led_count(host: str) -> int:
    r = http.get(f"http://{host}/json/info", timeout=10)
    r.raise_for_status()
    count: int = r.json()["leds"]["count"]
    return count


def send(host: str, leds: list[str]) -> None:
    """Hex colors from LED 0 up."""
    # JSON per-LED "i" is accepted but not shown on this lamp (0.13.3), so use UDP realtime:
    # DRGB protocol, timeout 255 = keep until the lamp is changed another way (app, JSON API)
    pkt = bytes([2, 255]) + b"".join(bytes.fromhex(c) for c in leds)
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(pkt, (host, 21324))
