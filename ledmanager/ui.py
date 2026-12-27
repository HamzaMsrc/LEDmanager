"""Sade GTK4 arayüzü."""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, GObject, Gtk

from . import devices, dialogs, effects
from .i18n import LANGUAGES, set_language, tr

MODES = ["rainbow", "blink", "breathing", "blocks"]
BLOCKS = ["color", "fade", "off"]
CSS = """
.block { padding: 8px 12px; border-radius: 10px; color: white; font-weight: bold; }
.block-color { background: #8a4fd0; }
.block-fade { background: #2f7fd8; }
.block-off { background: #5c5c66; }
.block spinbutton { font-weight: normal; }
"""


def setup_style():
    provider = Gtk.CssProvider()
    if hasattr(provider, "load_from_string"):
        provider.load_from_string(CSS)
    else:
        provider.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def block_editor(blocks, save):
    root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

    def rebuild():
        clear(root)
        palette = Gtk.Box(spacing=6, margin_bottom=8)
        for kind in BLOCKS:
            button = Gtk.Button(label="+ " + tr("block_" + kind))
            button.connect("clicked", add, kind)
            palette.append(button)
        root.append(palette)
        root.append(Gtk.Label(label=tr("repeat"),
                              xalign=0))
        for i, block in enumerate(blocks):
            root.append(block_widget(i, block))

    def changed():
        save()
        rebuild()

    def add(_button, kind):
        blocks.append({"type": kind, "color": [255, 255, 255], "ms": 1000})
        changed()

    def remove(_button, i):
        del blocks[i]
        changed()

    def dropped(_target, source, _x, _y, i):
        if 0 <= source < len(blocks):
            blocks.insert(i, blocks.pop(source))
            GLib.idle_add(changed)  # sürükleme bitmeden widget silinmesin
        return True

    def block_widget(i, block):
        box = Gtk.Box(spacing=10, margin_start=16)
        box.add_css_class("block")
        box.add_css_class("block-" + block["type"])
        box.append(Gtk.Image.new_from_icon_name("list-drag-handle-symbolic"))
        box.append(Gtk.Label(label=tr("block_" + block["type"]), xalign=0, hexpand=True))
        if block["type"] != "off":
            box.append(color_button(block["color"], lambda c: (
                block.update(color=c), save())))
        spin = Gtk.SpinButton.new_with_range(0.1, 60, 0.1)
        spin.set_value(block["ms"] / 1000)
        spin.connect("value-changed", lambda s: (
            block.update(ms=round(s.get_value() * 1000)), save()))
        box.append(spin)
        box.append(Gtk.Label(label=tr("seconds")))
        delete = Gtk.Button(icon_name="user-trash-symbolic")
        delete.connect("clicked", remove, i)
        box.append(delete)

        drag = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
        drag.connect("prepare", lambda *_: Gdk.ContentProvider.new_for_value(
            GObject.Value(GObject.TYPE_INT, i)))
        box.add_controller(drag)
        drop = Gtk.DropTarget.new(GObject.TYPE_INT, Gdk.DragAction.MOVE)
        drop.connect("drop", dropped, i)
        box.add_controller(drop)
        return box

    rebuild()
    return root


def color_button(rgb, on_change):
    rgba = Gdk.RGBA()
    rgba.red, rgba.green, rgba.blue = (v / 255 for v in rgb)
    rgba.alpha = 1
    button = Gtk.ColorDialogButton(dialog=Gtk.ColorDialog(with_alpha=False), rgba=rgba)

    def changed(btn, _param):
        c = btn.get_rgba()
        on_change([round(c.red * 255), round(c.green * 255), round(c.blue * 255)])

    button.connect("notify::rgba", changed)
    return button


def row(text, widget):
    box = Gtk.Box(spacing=12)
    box.append(Gtk.Label(label=text, xalign=0, hexpand=True))
    widget.set_valign(Gtk.Align.CENTER)
    box.append(widget)
    return box


def slider(low, high, value, on_change):
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, low, high, 1)
    scale.set_size_request(220, -1)
    scale.set_draw_value(True)
    scale.set_value(value)
    scale.connect("value-changed", lambda s: on_change(int(s.get_value())))
    return scale


def clear(box):
    while child := box.get_first_child():
        box.remove(child)


class LEDApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.msrcstudios.LEDmanager")
        self.win = None
        self.config = effects.load_config()
        self.effects = {}  # LED adları -> Effect
        self.devices = []
        self.known = []
        self.selected = None

    def do_activate(self):
        if self.win:
            self.win.present()
            return
        self.win = Gtk.ApplicationWindow(application=self, title="LED Manager",
                                         default_width=720, default_height=480)
        setup_style()
        self.app_settings = self.config.setdefault("_app", {})
        language = set_language(self.app_settings.get("language"))
        gtk_settings = Gtk.Settings.get_default()
        self.default_dark = gtk_settings.get_property("gtk-application-prefer-dark-theme")
        self._apply_theme(self.app_settings.get("theme", "system"))
        if not self.app_settings.get("resume", True):
            for key, value in self.config.items():
                if key != "_app":
                    value["running"] = False

        for name, callback in (
                ("settings", lambda *_: dialogs.show_settings(
                    self.win, self.app_settings, self._apply_theme, self._save)),
                ("about", lambda *_: dialogs.show_about(self.win))):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)
        action = Gio.SimpleAction.new_stateful(
            "language", GLib.VariantType.new("s"), GLib.Variant.new_string(language))
        action.connect("activate", self._on_language)
        self.add_action(action)

        header = Gtk.HeaderBar()
        self.menu_button = Gtk.MenuButton(icon_name="open-menu-symbolic",
                                          menu_model=self._menu())
        header.pack_end(self.menu_button)
        self.win.set_titlebar(header)
        self.listbox = Gtk.ListBox()
        self.listbox.connect("row-selected", self._on_select)
        side = Gtk.ScrolledWindow(child=self.listbox, width_request=220)
        self.detail = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                              margin_top=12, margin_bottom=12,
                              margin_start=12, margin_end=12)
        paned = Gtk.Paned(position=220)
        paned.set_start_child(side)
        paned.set_end_child(Gtk.ScrolledWindow(child=self.detail, hexpand=True))
        self.win.set_child(paned)
        self._refresh()
        GLib.timeout_add_seconds(2, self._watch)
        self.win.present()

    def do_shutdown(self):
        for effect in self.effects.values():
            effect.stop()
        Gtk.Application.do_shutdown(self)

    def _menu(self):
        languages = Gio.Menu()
        for code, name in LANGUAGES.items():
            languages.append(name, f"app.language::{code}")
        menu = Gio.Menu()
        menu.append(tr("settings"), "app.settings")
        menu.append_submenu(tr("language"), languages)
        menu.append(tr("about"), "app.about")
        return menu

    def _on_language(self, action, value):
        action.set_state(value)
        self.app_settings["language"] = set_language(value.get_string())
        self._save()
        self.menu_button.set_menu_model(self._menu())
        selected = self.listbox.get_selected_row()
        if selected:
            self._show(self.devices[selected.get_index()])
        else:
            clear(self.detail)
            self.detail.append(Gtk.Label(label=tr("no_devices")))

    def _apply_theme(self, theme):
        dark = theme == "dark"
        if theme == "system":
            dark = self.default_dark
            source = Gio.SettingsSchemaSource.get_default()
            if source and source.lookup("org.gnome.desktop.interface", True):
                scheme = Gio.Settings.new("org.gnome.desktop.interface")
                dark = scheme.get_string("color-scheme") == "prefer-dark"
        Gtk.Settings.get_default().set_property(
            "gtk-application-prefer-dark-theme", dark)

    def _save(self):
        try:
            effects.save_config(self.config)
        except OSError as e:
            print(f"Ayarlar kaydedilemedi: {e}")

    def _watch(self):
        if devices.list_leds() != self.known:
            self._refresh()
        return GLib.SOURCE_CONTINUE

    def _refresh(self):
        for effect in self.effects.values():
            effect.stop()
        self.effects.clear()
        self.known = devices.list_leds()
        self.devices = devices.discover()
        previous = self.selected
        self.listbox.remove_all()
        for device in self.devices:
            item = Gtk.Box(spacing=10, margin_top=8, margin_bottom=8,
                           margin_start=8, margin_end=8)
            item.append(Gtk.Image(icon_name=device.icon, pixel_size=24))
            item.append(Gtk.Label(label=device.name, xalign=0, wrap=True))
            self.listbox.append(item)
            if device.is_rgb and effects.settings_for(self.config, device.key)["running"]:
                self._start(device)
        index = next((i for i, d in enumerate(self.devices)
                      if self._id(d) == previous), 0)
        if self.devices:
            self.listbox.select_row(self.listbox.get_row_at_index(index))
        else:
            clear(self.detail)
            self.detail.append(Gtk.Label(label=tr("no_devices")))

    @staticmethod
    def _id(device):
        return tuple(led.sys_name for led in device.leds)

    def _start(self, device):
        self._stop(device)
        settings = effects.settings_for(self.config, device.key)
        self.effects[self._id(device)] = effects.Effect(device, settings)

    def _stop(self, device):
        effect = self.effects.pop(self._id(device), None)
        if effect:
            effect.stop()

    def _on_select(self, _listbox, listrow):
        if listrow:
            device = self.devices[listrow.get_index()]
            self.selected = self._id(device)
            self._show(device)

    def _show(self, device):
        clear(self.detail)
        header = Gtk.Box(spacing=12)
        header.append(Gtk.Image(icon_name=device.icon, pixel_size=48))
        header.append(Gtk.Label(label=device.name, wrap=True, xalign=0))
        self.detail.append(header)
        if not device.writable:
            self.detail.append(Gtk.Label(
                label=tr("no_permission"), wrap=True, xalign=0))
        if device.is_rgb:
            self._show_rgb(device)
        for led in device.other_leds:
            def set_value(value, led=led):
                led.write("brightness", value, force=True)

            if led.max == 1:
                widget = Gtk.Switch(active=led.brightness > 0)
                widget.connect("notify::active",
                               lambda s, _p, f=set_value: f(int(s.get_active())))
            else:
                widget = slider(0, led.max, led.brightness, set_value)
            self.detail.append(row(led.label, widget))

    def _show_rgb(self, device):
        settings = effects.settings_for(self.config, device.key)
        running = Gtk.Switch(active=settings["running"])

        def static_color(rgb):
            running.set_active(False)
            device.set_color(rgb)

        def toggled(switch, _param):
            settings["running"] = switch.get_active()
            (self._start if settings["running"] else self._stop)(device)
            self._save()

        running.connect("notify::active", toggled)
        self.detail.append(row(tr("static"), color_button([255, 255, 255], static_color)))
        if device.multi:
            led = device.multi
            self.detail.append(row(tr("brightness"), slider(
                0, led.max, led.brightness,
                lambda v: led.write("brightness", v, force=True))))
        self.detail.append(Gtk.Separator())
        self.detail.append(row(tr("effect"), running))

        mode = Gtk.DropDown.new_from_strings([tr(m) for m in MODES])
        mode.set_selected(MODES.index(settings["mode"]))
        self.detail.append(row(tr("effect_type"), mode))
        params = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.detail.append(params)

        def update(name, value):
            settings[name] = value
            self._save()

        def build():
            clear(params)
            current = settings["mode"]
            if current == "blocks":
                params.append(block_editor(settings["blocks"], self._save))
                return
            key = f"{current}_ms"
            text = tr("color_time" if current == "blink" else "cycle_time")
            params.append(row(text, slider(100, 10000, settings[key],
                                           lambda v: update(key, v))))
            if current == "breathing":
                params.append(row(tr("color"), color_button(
                    settings["color"], lambda c: update("color", c))))
            elif current == "blink":
                palette()

        def palette():
            colors = settings["colors"]
            box = Gtk.Box(spacing=6)
            for i, rgb in enumerate(colors):
                box.append(color_button(rgb, lambda c, i=i: (
                    colors.__setitem__(i, c), self._save())))

            def resize(add):
                colors.append([255, 255, 255]) if add else colors.pop()
                self._save()
                build()

            for label, add, enabled in (("+", True, len(colors) < 5),
                                        ("−", False, len(colors) > 1)):
                button = Gtk.Button(label=label, sensitive=enabled)
                button.connect("clicked", lambda _b, a=add: resize(a))
                box.append(button)
            params.append(row(tr("colors"), box))

        def mode_changed(dropdown, _param):
            update("mode", MODES[dropdown.get_selected()])
            build()

        mode.connect("notify::selected", mode_changed)
        build()
