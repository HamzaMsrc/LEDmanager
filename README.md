<div align="center">

<img src="data/icons/scalable/org.msrcstudios.LEDmanager.svg" width="96" alt="LEDmanager icon">

# LEDmanager

**Program the LEDs of your devices on Linux, block by block.**

</div>

## Blocks in action

Stack blocks on the left, watch the controller follow them.

<table>
  <tr>
    <th>Block sequence</th>
    <th>Result on a DualShock 4</th>
  </tr>
  <tr>
    <td width="40%"><img src="media/blocks.png" alt="Block editor"></td>
    <td width="60%"><img src="media/showcase.gif" alt="DualShock 4 lightbar playing a block sequence"></td>
  </tr>
</table>

## Features

- **Block editor:** show color, fade to, turn off; drag to reorder
- **Effects:** rainbow, blink, breathing
- **Any LED the kernel exposes** in `/sys/class/leds`: gamepad lightbars, keyboard LEDs and more
- English, Deutsch, Türkçe
- Light and dark theme

## Install (Fedora)

Download the `.rpm` from [Releases](https://github.com/HamzaMsrc/LEDmanager/releases), then:

```bash
sudo dnf install ./ledmanager-*.noarch.rpm
```

No extra permission commands are needed.

## Run from source

```bash
git clone https://github.com/HamzaMsrc/LEDmanager.git
cd LEDmanager
sudo cp data/99-ledmanager.rules /etc/udev/rules.d/
sudo udevadm control --reload
sudo udevadm trigger --subsystem-match=leds --action=add
python3 -m ledmanager
```

## Good to know

- Tested with a DualShock 4. Other devices may behave differently; please open an issue.
- Only LEDs with a kernel driver show up. Many RGB keyboards and mice do not.
- The udev rule lets **any local user or program** change LED values.
- Effects run while the app is open.

## Support

If LEDmanager saves you time or makes your setup glow, you can support the project:

[![Ko-fi](media/supportme.png)](https://ko-fi.com/msrcstudios)

## License

[GPL-3.0-or-later](LICENSE) · Made by <img src="data/icons/MSRC/MSRC-Studios_White.svg" height="80" alt="MSRC Studios" align="middle">


### Powered By

<img src="media/gplv3-127x51.png" height="80" alt="GPL" align="middle"> <img src="media/spinnin_tux.gif" height="80" alt="Linux" align="middle">
