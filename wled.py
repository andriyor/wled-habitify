"""WLED lamp: on/off over the JSON API, LED colors over UDP realtime."""
import json
import socket
import urllib.request


def state(host, state):
    req = urllib.request.Request(f"http://{host}/json/state", json.dumps(state).encode(),
                                 {"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=10).read()


def led_count(host):
    with urllib.request.urlopen(f"http://{host}/json/info", timeout=10) as r:
        return json.load(r)["leds"]["count"]


def send(host, leds):
    """Hex colors from LED 0 up."""
    # JSON per-LED "i" is accepted but not shown on this lamp (0.13.3), so use UDP realtime:
    # DRGB protocol, timeout 255 = keep until the lamp is changed another way (app, JSON API)
    pkt = bytes([2, 255]) + b"".join(bytes.fromhex(c) for c in leds)
    socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(pkt, (host, 21324))
