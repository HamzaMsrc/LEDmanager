"""Efekt motoru ve ayarların kaydedilmesi."""
import colorsys
import json
import math
import os
import time

from gi.repository import GLib

CONFIG_PATH = os.path.join(GLib.get_user_config_dir(), "ledmanager", "config.json")
TICK_MS = 30

DEFAULTS = {
    "mode": "rainbow",
    "running": False,
    "rainbow_ms": 4000,
    "blink_ms": 500,
    "breathing_ms": 3000,
    "colors": [[255, 0, 0], [0, 255, 0], [0, 0, 255]],
    "color": [255, 255, 255],
    "blocks": [
        {"type": "color", "color": [255, 0, 0], "ms": 1000},
        {"type": "fade", "color": [0, 0, 255], "ms": 1500},
    ],
}


def load_config():
    try:
        with open(CONFIG_PATH) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(data):
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, CONFIG_PATH)


def settings_for(config, key):
    settings = config.setdefault(key, {})
    for name, value in DEFAULTS.items():
        settings.setdefault(name, json.loads(json.dumps(value)))
    return settings


def color_at(settings, elapsed_ms):
    mode = settings["mode"]
    if mode == "blink":
        colors = settings["colors"]
        return colors[int(elapsed_ms // settings["blink_ms"]) % len(colors)]
    if mode == "blocks":
        return block_color(settings["blocks"], elapsed_ms)
    period = settings[f"{mode}_ms"]
    phase = (elapsed_ms % period) / period
    if mode == "rainbow":
        return [v * 255 for v in colorsys.hsv_to_rgb(phase, 1, 1)]
    factor = (1 - math.cos(phase * 2 * math.pi)) / 2
    return [v * factor for v in settings["color"]]


def block_color(blocks, elapsed_ms):
    """Bloklar sırayla ve döngü halinde oynar."""
    if not blocks:
        return [0, 0, 0]
    t = elapsed_ms % sum(b["ms"] for b in blocks)
    previous = [0, 0, 0] if blocks[-1]["type"] == "off" else blocks[-1]["color"]
    for block in blocks:
        target = [0, 0, 0] if block["type"] == "off" else block["color"]
        if t < block["ms"]:
            if block["type"] != "fade":
                return target
            k = t / block["ms"]
            return [a + (b - a) * k for a, b in zip(previous, target)]
        t -= block["ms"]
        previous = target
    return previous


class Effect:
    def __init__(self, device, settings):
        self.device = device
        self.settings = settings  # canlı okunur, yeniden başlatma gerekmez
        self.start = time.monotonic()
        self.source = GLib.timeout_add(TICK_MS, self._tick)

    def _tick(self):
        elapsed = (time.monotonic() - self.start) * 1000
        self.device.set_color(color_at(self.settings, elapsed))
        return GLib.SOURCE_CONTINUE

    def stop(self):
        if self.source:
            GLib.source_remove(self.source)
            self.source = None
