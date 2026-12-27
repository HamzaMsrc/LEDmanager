#!/bin/sh
# Kuralı yükle ve takılı cihazlara hemen uygula
udevadm control --reload || true
udevadm trigger --subsystem-match=leds --action=add || true
