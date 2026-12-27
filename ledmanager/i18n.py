"""EN / DE / TR metinleri."""
from gi.repository import GLib

LANGUAGES = {"en": "English", "de": "Deutsch", "tr": "Türkçe"}
_current = "en"

# anahtar: (English, Deutsch, Türkçe)
TEXTS = {
    "settings": ("Settings", "Einstellungen", "Ayarlar"),
    "language": ("Language", "Sprache", "Dil"),
    "about": ("About", "Über", "Hakkında"),
    "theme": ("Theme", "Design", "Tema"),
    "system": ("System", "System", "Sistem"),
    "light": ("Light", "Hell", "Açık"),
    "dark": ("Dark", "Dunkel", "Koyu"),
    "resume": ("Resume effects on startup", "Effekte beim Start fortsetzen",
               "Açılışta efektleri sürdür"),
    "description": ("Control the LEDs of your connected devices:\ncolors, effects and block sequences.",
                    "Steuere die LEDs deiner Geräte:\nFarben, Effekte und Blocksequenzen.",
                    "Bağlı cihazlarının LED’lerini yönet:\nrenkler, efektler ve blok sekansları."),
    "no_devices": ("No LED devices found.", "Keine LED-Geräte gefunden.",
                   "LED cihazı bulunamadı."),
    "no_permission": ("No write permission. Install data/99-ledmanager.rules.",
                      "Keine Schreibrechte. Installiere data/99-ledmanager.rules.",
                      "Yazma izni yok. data/99-ledmanager.rules dosyasını kur."),
    "static": ("Static color", "Feste Farbe", "Sabit renk"),
    "brightness": ("Brightness", "Helligkeit", "Parlaklık"),
    "effect": ("Effect", "Effekt", "Efekt"),
    "effect_type": ("Effect type", "Effektart", "Efekt türü"),
    "rainbow": ("Rainbow", "Regenbogen", "Gökkuşağı"),
    "blink": ("Blink", "Blinken", "Yanıp sönme"),
    "breathing": ("Breathing", "Atmen", "Nefes alma"),
    "blocks": ("Blocks", "Blöcke", "Bloklar"),
    "color_time": ("Time per color (ms)", "Dauer pro Farbe (ms)", "Renk süresi (ms)"),
    "cycle_time": ("Cycle time (ms)", "Zyklusdauer (ms)", "Döngü süresi (ms)"),
    "color": ("Color", "Farbe", "Renk"),
    "colors": ("Colors", "Farben", "Renkler"),
    "block_color": ("Show color", "Farbe zeigen", "Renk yak"),
    "block_fade": ("Fade to", "Überblenden zu", "Yumuşak geçiş"),
    "block_off": ("Turn off", "Ausschalten", "Söndür"),
    "repeat": ("↻ Repeats forever (drag to reorder)",
               "↻ Endlosschleife (zum Sortieren ziehen)",
               "↻ Sürekli tekrarla (sıralamak için sürükle)"),
    "seconds": ("s", "s", "sn"),
}


def set_language(code):
    global _current
    if code not in LANGUAGES:
        system = GLib.get_language_names()[0][:2]
        code = system if system in LANGUAGES else "en"
    _current = code
    return code


def tr(key):
    return TEXTS[key][list(LANGUAGES).index(_current)]
