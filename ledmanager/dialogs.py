"""Hakkında ve Ayarlar pencereleri."""
import os

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from . import __version__
from .i18n import tr

ICONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "data", "icons")
THEMES = ["system", "light", "dark"]


def _window(parent, title, width):
    win = Gtk.Window(title=title, transient_for=parent, modal=True,
                     default_width=width, resizable=False)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                  margin_top=20, margin_bottom=20, margin_start=20, margin_end=20)
    win.set_child(box)
    return win, box


class Logo(Gtk.Widget):
    """Dokuyu sabit boyutta çizer; GTK onu pencereye yaymaz."""

    def __init__(self, texture, width, height):
        super().__init__(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.texture = texture
        self.size = (width, height)

    def do_measure(self, orientation, _for_size):
        length = self.size[0 if orientation == Gtk.Orientation.HORIZONTAL else 1]
        return length, length, -1, -1

    def do_snapshot(self, snapshot):
        self.texture.snapshot(snapshot, self.get_width(), self.get_height())


def _picture(path, width, height, scale):
    """SVG'yi ekran çözünürlüğünden yüksek çizip istenen boyutta gösterir."""
    factor = scale * 2
    try:
        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(
            path, width * factor, height * factor, True)
    except GLib.Error as e:
        print(f"Logo yüklenemedi: {e.message}")
        return None
    return Logo(Gdk.Texture.new_for_pixbuf(pixbuf),
                round(pixbuf.get_width() / factor),
                round(pixbuf.get_height() / factor))


def show_about(parent):
    win, box = _window(parent, tr("about"), 360)
    logo = _picture(os.path.join(ICONS, "scalable", "org.msrcstudios.LEDmanager.svg"),
                    112, 112, parent.get_scale_factor())
    if logo:
        box.append(logo)
    title = Gtk.Label()
    title.set_markup(f"<span size='xx-large' weight='bold'>LEDmanager</span>\n{__version__}")
    title.set_justify(Gtk.Justification.CENTER)
    box.append(title)
    box.append(Gtk.Label(label=tr("description"), wrap=True,
                         justify=Gtk.Justification.CENTER))
    box.append(Gtk.LinkButton(uri="https://github.com/HamzaMsrc/LEDmanager",
                              label="GitHub", halign=Gtk.Align.CENTER))
    box.append(Gtk.Separator())
    dark = Gtk.Settings.get_default().get_property("gtk-application-prefer-dark-theme")
    color = "White" if dark else "Black"
    brand = _picture(os.path.join(ICONS, "MSRC", f"MSRC-Studios_{color}.svg"), 180, 90,
                     parent.get_scale_factor())
    box.append(brand or Gtk.Label(label="MSRC Studios"))
    win.present()


def show_settings(parent, settings, on_theme, save):
    win, box = _window(parent, tr("settings"), 360)

    def line(text, widget):
        row = Gtk.Box(spacing=12)
        row.append(Gtk.Label(label=text, xalign=0, hexpand=True))
        widget.set_valign(Gtk.Align.CENTER)
        row.append(widget)
        box.append(row)

    theme = Gtk.DropDown.new_from_strings([tr(t) for t in THEMES])
    theme.set_selected(THEMES.index(settings.get("theme", "system")))

    def theme_changed(dropdown, _param):
        settings["theme"] = THEMES[dropdown.get_selected()]
        on_theme(settings["theme"])
        save()

    theme.connect("notify::selected", theme_changed)
    line(tr("theme"), theme)

    resume = Gtk.Switch(active=settings.get("resume", True))

    def resume_changed(switch, _param):
        settings["resume"] = switch.get_active()
        save()

    resume.connect("notify::active", resume_changed)
    line(tr("resume"), resume)
    win.present()
