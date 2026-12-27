"""/sys/class/leds altındaki cihazları bulur ve LED'lere yazar."""
import os
import re

BASE_PATH = "/sys/class/leds"

KNOWN_NAMES = {
    ("054c", "05c4"): "DualShock 4",
    ("054c", "09cc"): "DualShock 4",
    ("054c", "0ce6"): "DualSense",
    ("054c", "0df2"): "DualSense Edge",
}


def _read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


class Led:
    def __init__(self, sys_name):
        self.sys_name = sys_name
        self.path = os.path.join(BASE_PATH, sys_name)
        self.channel = sys_name.rsplit(":", 1)[-1]
        self.label = self.channel.replace("_", " ").replace("-", " ").title()
        self.max = int(_read(f"{self.path}/max_brightness", "255") or 255)
        self.colors = _read(f"{self.path}/multi_index").split()
        self._cache = {}

    @property
    def writable(self):
        files = ["brightness"] + (["multi_intensity"] if self.colors else [])
        return all(os.access(f"{self.path}/{f}", os.W_OK) for f in files)

    @property
    def brightness(self):
        return int(_read(f"{self.path}/brightness", "0") or 0)

    def write(self, attr, value, force=False):
        value = str(value)
        if not force and self._cache.get(attr) == value:
            return
        try:
            with open(f"{self.path}/{attr}", "w") as f:
                f.write(value)
            self._cache[attr] = value
        except OSError as e:
            self._cache.pop(attr, None)
            print(f"Yazılamadı: {self.sys_name}/{attr}: {e}")


class Device:
    def __init__(self, key, name, leds):
        self.key = key  # inputN gibi değişen numaralardan bağımsız
        self.name = name
        self.leds = leds
        self.multi = next((led for led in leds if led.colors), None)
        by_channel = {led.channel: led for led in leds}
        trio = [by_channel.get(c) for c in ("red", "green", "blue")]
        self.trio = trio if all(trio) else None
        self.master = by_channel.get("global") if self.trio else None

    @property
    def icon(self):
        name = self.name.lower()
        channels = {led.channel for led in self.leds}
        if any(w in name for w in ("dualsense", "dualshock", "controller",
                                   "gamepad", "joy-con", "xbox")):
            kind = "input-gaming"
        elif "mouse" in name:
            kind = "input-mouse"
        elif ("keyboard" in name or "kbd_backlight" in channels
              or channels & {"capslock", "numlock", "scrolllock"}):
            kind = "input-keyboard"
        elif name.startswith(("phy", "iwlwifi")):
            kind = "network-wireless"
        else:
            kind = "display-brightness"
        return kind + "-symbolic"

    @property
    def is_rgb(self):
        return bool(self.multi or self.trio)

    @property
    def other_leds(self):
        used = [self.multi, self.master] + (self.trio or [])
        return [led for led in self.leds if led not in used]

    @property
    def writable(self):
        return all(led.writable for led in self.leds)

    def set_color(self, rgb):
        rgb = [max(0, min(255, int(v))) for v in rgb]
        if self.multi:
            values = dict(zip(("red", "green", "blue"), rgb))
            led = self.multi
            led.write("multi_intensity",
                      " ".join(str(values.get(c, 0)) for c in led.colors))
            # multi_intensity değişikliği brightness yazılınca uygulanır
            led._cache.pop("brightness", None)
            led.write("brightness", led.brightness or led.max)
        elif self.trio:
            if self.master:
                self.master.write("brightness", self.master.max)
            for led, value in zip(self.trio, rgb):
                led.write("brightness", round(value * led.max / 255))


def _parent_name(parent):
    name = _read(f"{parent}/name")
    if name:
        return name
    match = re.search(r"^HID_NAME=(.+)$", _read(f"{parent}/uevent"), re.M)
    return match.group(1) if match else ""


def _parent_ids(parent):
    match = re.search(r"[0-9A-F]{4}:([0-9A-F]{4}):([0-9A-F]{4})\.", parent)
    if match:
        return match.group(1).lower(), match.group(2).lower()
    vid, pid = _read(f"{parent}/id/vendor"), _read(f"{parent}/id/product")
    return (vid, pid) if vid else None


def list_leds():
    try:
        return sorted(os.listdir(BASE_PATH))
    except OSError:
        return []


def discover():
    groups = {}
    for sys_name in list_leds():
        link = os.path.join(BASE_PATH, sys_name, "device")
        if os.path.exists(link):
            parent = os.path.realpath(link)
        else:
            parent = "virtual:" + sys_name.split(":")[0]
        groups.setdefault(parent, []).append(Led(sys_name))

    devices = []
    for parent, leds in groups.items():
        ids = _parent_ids(parent)
        name = (KNOWN_NAMES.get(ids) or _parent_name(parent)
                or leds[0].sys_name.split(":")[0] or leds[0].sys_name)
        key = f"{ids[0]}:{ids[1]}:{name}" if ids else name
        devices.append(Device(key, name, leds))
    return sorted(devices, key=lambda d: (not d.is_rgb, d.name))
