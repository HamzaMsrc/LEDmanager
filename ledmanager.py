import os
import sys
import re
import math
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, Gio, GLib, Gdk

if os.geteuid() != 0:
    print("Hata: 'sudo' gereklidir!")
    sys.exit(1)

BASE_PATH = "/sys/class/leds"

GAMEPAD_DB = {
    "054c": "PlayStation",       "0ce6": "PlayStation 5 (DualSense)",
    "09cc": "PlayStation 4",     "045e": "Xbox",
    "02d1": "Xbox One",          "02dd": "Xbox One S",
    "02e3": "Xbox Elite",        "0b00": "Xbox Elite 2",
    "0b05": "Xbox Series X|S",   "057e": "Nintendo",
    "2006": "Joy-Con (L)",       "2007": "Joy-Con (R)",
    "2009": "Switch Pro",        "200e": "Joy-Con Çift",
    "28de": "Steam Controller",  "2dc8": "8BitDo",
    "046d": "Logitech Gamepad",  "0079": "Gamepad (3. Parti)",
    "0e8f": "Gamepad (3. Parti)","1532": "Razer Gamepad",
}


# ── Yeni Akıllı Loop Engine ──────────────────────────────────────────────────
class PresetEngine:
    TICK_MS = 16

    def __init__(self, led_map, config):
        self.led_map = led_map
        self.config = config  # {"mode": "rainbow"/"blink"/"breathing", "params": {...}}
        self._src = None
        self._running = False
        self._elapsed = 0
        self._blink_idx = 0

    def start(self):
        self._running = True
        self._elapsed = 0
        self._blink_idx = 0
        self._src = GLib.timeout_add(self.TICK_MS, self._tick)

    def stop(self):
        self._running = False
        if self._src:
            GLib.source_remove(self._src)
            self._src = None

    def _write(self, r, g, b):
        for ch, val in (("red", r), ("green", g), ("blue", b)):
            p = self.led_map.get(ch)
            if p:
                try:
                    with open(p, "w") as f:
                        f.write(str(max(0, min(255, int(val)))))
                except Exception:
                    pass
        gp = self.led_map.get("global")
        if gp:
            lum = int((int(r)*299 + int(g)*587 + int(b)*114) / 1000)
            try:
                with open(gp, "w") as f:
                    f.write(str(lum))
            except Exception:
                pass

    def _tick(self):
        if not self._running:
            return False

        mode = self.config.get("mode")
        params = self.config.get("params", {})

        if mode == "rainbow":
            speed = params.get("speed", 2000)
            hue = (self._elapsed % speed) / speed
            r, g, b = self._hsv_to_rgb(hue, 1.0, 1.0)
            self._write(r, g, b)
            self._elapsed += self.TICK_MS

        elif mode == "blink":
            colors = params.get("colors", [(255, 0, 0)])
            duration = params.get("duration", 500)
            if colors:
                idx = (self._elapsed // duration) % len(colors)
                r, g, b = colors[idx]
                self._write(r, g, b)
            self._elapsed += self.TICK_MS

        elif mode == "breathing":
            speed = params.get("speed", 3000)
            color = params.get("color", (255, 255, 255))
            angle = (self._elapsed % speed) / speed * 2 * math.pi
            factor = (math.sin(angle - math.pi / 2) + 1.0) / 2.0
            r = int(color[0] * factor)
            g = int(color[1] * factor)
            b = int(color[2] * factor)
            self._write(r, g, b)
            self._elapsed += self.TICK_MS

        return self._running

    @staticmethod
    def _hsv_to_rgb(h, s, v):
        i = math.floor(h * 6)
        f = h * 6 - i
        p = v * (1 - s)
        q = v * (1 - f * s)
        t = v * (1 - (1 - f) * s)
        r, g, b = 0, 0, 0
        if i % 6 == 0: r, g, b = v, t, p
        elif i % 6 == 1: r, g, b = q, v, p
        elif i % 6 == 2: r, g, b = p, v, t
        elif i % 6 == 3: r, g, b = p, q, v
        elif i % 6 == 4: r, g, b = t, p, v
        elif i % 6 == 5: r, g, b = v, p, q
        return int(r * 255), int(g * 255), int(b * 255)


# ── Uygulama ──────────────────────────────────────────────────────────────────
class GridLEDApp(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id="com.hamza.gridled",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self._engines = {}
        self._device_configs = {}

    def do_activate(self):
        style_manager = Adw.StyleManager.get_default()
        style_manager.set_color_scheme(Adw.ColorScheme.PREFER_DARK)

        win = Adw.ApplicationWindow(application=self)
        win.set_title("LED Manager")
        win.set_default_size(750, 620)
        win.connect("destroy", lambda *_: [e.stop() for e in self._engines.values()])
        self.nav = Adw.NavigationView()
        win.set_content(self.nav)
        self.nav.add(Adw.NavigationPage.new(self._main_page(), "Cihazlar"))
        win.present()

    def _main_page(self):
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        devices = self._analyze()

        if not devices:
            sp = Adw.StatusPage()
            sp.set_icon_name("computer-symbolic")
            sp.set_title("Cihaz Bulunamadı")
            sp.set_description("Bağlı LED cihazı yok.")
            tv.set_content(sp)
            return tv

        scroll = Gtk.ScrolledWindow(vexpand=True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp(maximum_size=900, margin_top=24, margin_bottom=24,
                          margin_start=16, margin_end=16)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        clamp.set_child(outer)
        scroll.set_child(clamp)
        tv.set_content(scroll)

        banner = Adw.PreferencesGroup(title="Bağlı Donanımlar",
                                      description="LED kanallarını yönetmek için bir cihaz seçin")
        outer.append(banner)

        flowbox = Gtk.FlowBox()
        flowbox.set_valign(Gtk.Align.START)
        flowbox.set_homogeneous(True)
        flowbox.set_max_children_per_line(4)
        flowbox.set_min_children_per_line(2)
        flowbox.set_column_spacing(16)
        flowbox.set_row_spacing(16)
        flowbox.set_selection_mode(Gtk.SelectionMode.NONE)
        outer.append(flowbox)

        for dev_name, led_list in devices.items():
            btn = Gtk.Button()
            btn.add_css_class("card")       
            btn.set_size_request(140, 140)

            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            inner.set_valign(Gtk.Align.CENTER)
            inner.set_halign(Gtk.Align.CENTER)
            inner.set_margin_top(12)
            inner.set_margin_bottom(12)
            inner.set_margin_start(12)
            inner.set_margin_end(12)

            nl = Gtk.Label(label=dev_name)
            nl.add_css_class("heading")
            nl.set_max_width_chars(14)
            nl.set_ellipsize(3)
            nl.set_justify(Gtk.Justification.CENTER)
            nl.set_halign(Gtk.Align.CENTER)
            inner.append(nl)

            sl = Gtk.Label(label=f"{len(led_list)} kanal")
            sl.add_css_class("caption")
            sl.set_halign(Gtk.Align.CENTER)
            inner.append(sl)

            btn.set_child(inner)
            btn.connect("clicked", self._open_detail, dev_name, led_list)
            flowbox.append(btn)

        return tv

    def _open_detail(self, _btn, dev_name, led_list):
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())

        scroll = Gtk.ScrolledWindow(vexpand=True)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp(maximum_size=700, margin_top=24, margin_bottom=32,
                          margin_start=12, margin_end=12)

        page = Adw.PreferencesPage()
        clamp.set_child(page)
        scroll.set_child(clamp)
        tv.set_content(scroll)

        # ── Manuel Kanallar ──
        ch_group = Adw.PreferencesGroup(title="Kanallar", description="Statik renk ayarları")
        page.add(ch_group)
        for led in led_list:
            ch_group.add(self._led_row(led))

        # ── Şablon Efektleri (Yalnızca RGB donanımlarda aktif) ──
        led_map = self._led_map(led_list)
        if led_map:
            if dev_name not in self._device_configs:
                self._device_configs[dev_name] = {
                    "mode": "rainbow",
                    "is_running": False, # Oynat/Durdur durumu için eklendi
                    "params": {
                        "speed": 2000,
                        "duration": 500,
                        "colors": [(255, 0, 0), (0, 255, 0), (0, 0, 255)],
                        "color": (255, 255, 255)
                    }
                }
            
            preset_group = Adw.PreferencesGroup(title="Hazır Efekt Şablonları", 
                                                description="Efektler arka planda çalışmaya devam eder")
            page.add(preset_group)
            self._build_presets_ui(dev_name, led_map, preset_group)

        self.nav.push(Adw.NavigationPage.new(tv, dev_name))

    def _led_row(self, led):
        path     = os.path.join(BASE_PATH, led, "brightness")
        max_path = os.path.join(BASE_PATH, led, "max_brightness")
        cur, mx  = 0, 255
        try:
            with open(path)     as f: cur = int(f.read().strip())
        except Exception: pass
        try:
            with open(max_path) as f: mx  = int(f.read().strip())
        except Exception: pass

        row = Adw.ActionRow(title=self._clean(led))

        if mx == 1:
            sw = Gtk.Switch(valign=Gtk.Align.CENTER, active=(cur == 1))
            sw.connect("state-set", self._on_toggle, path)
            row.add_suffix(sw)
            row.set_activatable_widget(sw)
        else:
            vl = Gtk.Label(label=str(cur), valign=Gtk.Align.CENTER, width_chars=3, xalign=1.0)
            sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, mx, 1)
            sc.set_size_request(180, -1)
            sc.set_draw_value(False)
            sc.set_value(cur)
            sc.set_valign(Gtk.Align.CENTER)
            sc.connect("value-changed", self._on_slide, path, vl)
            row.add_suffix(vl)
            row.add_suffix(sc)
        return row

    # ── Yeni Şablon Arayüzü Yönetimi ──────────────────────────────────────────
    def _build_presets_ui(self, dev_name, led_map, group):
        cfg = self._device_configs[dev_name]

        # Durum Satırı ve Oynat/Durdur Butonu
        status_row = Adw.ActionRow(title="Efekt Durumu")
        
        play_btn = Gtk.Button(valign=Gtk.Align.CENTER)
        play_btn.add_css_class("circular")
        status_row.add_suffix(play_btn)
        group.add(status_row)

        # Şablon Seçici (Combo Row)
        mode_row = Adw.ComboRow(title="Efekt Modu")
        mode_row.set_model(Gtk.StringList.new(["Gökkuşağı (RGB)", "Renkler Arası Yanıp Sönme", "Nefes Alma (Breathing)"]))
        mode_idx = 0 if cfg["mode"] == "rainbow" else (1 if cfg["mode"] == "blink" else 2)
        mode_row.set_selected(mode_idx)
        group.add(mode_row)

        # Dinamik Parametre Kutusu
        param_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        group.add(param_box)

        def update_ui_state():
            # Motorun durumuna göre butonu ve yazı metnini güncelle
            if cfg["is_running"]:
                status_row.set_subtitle("Aktif (Arka Planda)")
                play_btn.set_icon_name("media-playback-stop-symbolic")
                play_btn.remove_css_class("suggested-action")
                play_btn.add_css_class("destructive-action")
            else:
                status_row.set_subtitle("Durduruldu")
                play_btn.set_icon_name("media-playback-start-symbolic")
                play_btn.remove_css_class("destructive-action")
                play_btn.add_css_class("suggested-action")

        def apply_engine_state():
            if cfg["is_running"]:
                if dev_name in self._engines:
                    self._engines[dev_name].stop()
                eng = PresetEngine(led_map, cfg)
                self._engines[dev_name] = eng
                eng.start()
            else:
                if dev_name in self._engines:
                    self._engines[dev_name].stop()
            update_ui_state()

        def on_play_clicked(_btn):
            cfg["is_running"] = not cfg["is_running"]
            apply_engine_state()

        play_btn.connect("clicked", on_play_clicked)

        def refresh_params(*_):
            while param_box.get_first_child():
                param_box.remove(param_box.get_first_child())

            sel = mode_row.get_selected()
            if sel == 0:
                cfg["mode"] = "rainbow"
                row = Adw.ActionRow(title="Geçiş Hızı (ms)")
                lbl = Gtk.Label(label=f"{cfg['params']['speed']} ms", valign=Gtk.Align.CENTER)
                sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 500, 10000, 250)
                sc.set_draw_value(False)
                sc.set_value(cfg['params']['speed'])
                sc.set_size_request(180, -1)
                sc.connect("value-changed", lambda s: [
                    cfg["params"].update({"speed": int(s.get_value())}),
                    lbl.set_text(f"{int(s.get_value())} ms"),
                    apply_engine_state()
                ])
                row.add_suffix(sc)
                row.add_suffix(lbl)
                param_box.append(row)

            elif sel == 1:
                cfg["mode"] = "blink"
                row = Adw.ActionRow(title="Yanma Süresi (ms)")
                lbl = Gtk.Label(label=f"{cfg['params']['duration']} ms", valign=Gtk.Align.CENTER)
                sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 100, 3000, 50)
                sc.set_draw_value(False)
                sc.set_value(cfg['params']['duration'])
                sc.set_size_request(180, -1)
                sc.connect("value-changed", lambda s: [
                    cfg["params"].update({"duration": int(s.get_value())}),
                    lbl.set_text(f"{int(s.get_value())} ms"),
                    apply_engine_state()
                ])
                row.add_suffix(sc)
                row.add_suffix(lbl)
                param_box.append(row)

                color_list_row = Adw.ActionRow(title="Renk Paleti (Maks 5)")
                palette_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6, valign=Gtk.Align.CENTER)
                
                def rebuild_palette():
                    while palette_box.get_first_child():
                        palette_box.remove(palette_box.get_first_child())
                    
                    for idx, (r, g, b) in enumerate(cfg["params"]["colors"]):
                        btn = Gtk.Button(valign=Gtk.Align.CENTER)
                        btn.set_size_request(28, 28)
                        btn.add_css_class("circular")
                        self._apply_swatch(btn, r, g, b)
                        # Hata düzeltmesi: self.nav.get_root() kullanılarak doğru üst pencere referansı verildi
                        btn.connect("clicked", lambda _, i=idx: self._pick_preset_color(
                            cfg["params"]["colors"], i, self.nav.get_root(), lambda: [rebuild_palette(), apply_engine_state()]
                        ))
                        palette_box.append(btn)
                    
                    if len(cfg["params"]["colors"]) < 5:
                        add_btn = Gtk.Button(icon_name="list-add-symbolic", valign=Gtk.Align.CENTER)
                        add_btn.add_css_class("flat")
                        add_btn.connect("clicked", lambda _: [
                            cfg["params"]["colors"].append((255, 255, 255)),
                            rebuild_palette(),
                            apply_engine_state()
                        ])
                        palette_box.append(add_btn)

                    if len(cfg["params"]["colors"]) > 1:
                        rem_btn = Gtk.Button(icon_name="edit-delete-symbolic", valign=Gtk.Align.CENTER)
                        rem_btn.add_css_class("flat")
                        rem_btn.add_css_class("destructive-action")
                        rem_btn.connect("clicked", lambda _: [
                            cfg["params"]["colors"].pop(),
                            rebuild_palette(),
                            apply_engine_state()
                        ])
                        palette_box.append(rem_btn)

                rebuild_palette()
                color_list_row.add_suffix(palette_box)
                param_box.append(color_list_row)

            elif sel == 2:
                cfg["mode"] = "breathing"
                row = Adw.ActionRow(title="Nefes Periyodu (ms)")
                lbl = Gtk.Label(label=f"{cfg['params'].get('speed', 3000)} ms", valign=Gtk.Align.CENTER)
                sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1000, 8000, 250)
                sc.set_draw_value(False)
                sc.set_value(cfg['params'].get('speed', 3000))
                sc.set_size_request(180, -1)
                sc.connect("value-changed", lambda s: [
                    cfg["params"].update({"speed": int(s.get_value())}),
                    lbl.set_text(f"{int(s.get_value())} ms"),
                    apply_engine_state()
                ])
                row.add_suffix(sc)
                row.add_suffix(lbl)
                param_box.append(row)

                color_row = Adw.ActionRow(title="Nefes Rengi")
                br, bg, bb = cfg["params"].get("color", (255, 255, 255))
                swatch = Gtk.Button(valign=Gtk.Align.CENTER)
                swatch.set_size_request(32, 32)
                swatch.add_css_class("circular")
                self._apply_swatch(swatch, br, bg, bb)
                
                def update_breath_color(r, g, b):
                    cfg["params"]["color"] = (r, g, b)
                    self._apply_swatch(swatch, r, g, b)
                    apply_engine_state()

                # Hata düzeltmesi: self.nav.get_root() kullanılarak doğru üst pencere referansı verildi
                swatch.connect("clicked", lambda _: self._pick_single_color(
                    cfg["params"].get("color", (255, 255, 255)), self.nav.get_root(), update_breath_color
                ))
                color_row.add_suffix(swatch)
                param_box.append(color_row)

            apply_engine_state()

        mode_row.connect("notify::selected", refresh_params)
        
        # İlk yükleme durumu
        refresh_params()
        update_ui_state()

    # ── Yardımcı Renk Seçiciler ───────────────────────────────────────────────
    def _pick_preset_color(self, color_list, idx, window, callback):
        def on_selected(r, g, b):
            color_list[idx] = (r, g, b)
            callback()

        curr = color_list[idx]
        self._pick_single_color(curr, window, on_selected)

    def _pick_single_color(self, current_rgb, window, callback):
        try:
            dlg = Gtk.ColorDialog(title="Renk Seç")
            init = Gdk.RGBA()
            init.red, init.green, init.blue, init.alpha = current_rgb[0]/255, current_rgb[1]/255, current_rgb[2]/255, 1.0
            dlg.choose_rgba(window, init, None, lambda d, res: [
                callback(int(rgba.red*255), int(rgba.green*255), int(rgba.blue*255))
                for rgba in [d.choose_rgba_finish(res)] if rgba
            ])
        except AttributeError:
            dlg = Gtk.ColorChooserDialog(title="Renk Seç", transient_for=window)
            c = Gdk.RGBA()
            c.red, c.green, c.blue, c.alpha = current_rgb[0]/255, current_rgb[1]/255, current_rgb[2]/255, 1.0
            dlg.set_rgba(c)
            dlg.connect("response", lambda d, resp: [
                callback(int(d.get_rgba().red*255), int(d.get_rgba().green*255), int(d.get_rgba().blue*255))
                if resp == Gtk.ResponseType.OK else None, d.destroy()
            ])
            dlg.present()

    def _apply_swatch(self, btn, r, g, b):
        prov = Gtk.CssProvider()
        prov.load_from_data(f"button {{ background-color: rgb({r},{g},{b}); }}".encode())
        btn.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def _led_map(self, led_list):
        m = {}
        for led in led_list:
            n = led.lower()
            for ch in ("red", "green", "blue", "global"):
                if f":{ch}" in n or n.endswith(ch):
                    m[ch] = os.path.join(BASE_PATH, led, "brightness")
        return m

    def _on_slide(self, sc, path, lbl):
        v = int(sc.get_value()); lbl.set_text(str(v))
        try:
            with open(path, "w") as f: f.write(str(v))
        except Exception as e: print(f"Hata: {e}")

    def _on_toggle(self, sw, state, path):
        try:
            with open(path, "w") as f: f.write("1" if state else "0")
        except Exception as e: print(f"Hata: {e}")
        return False

    def _analyze(self):
        if not os.path.exists(BASE_PATH): return {}
        raw = sorted(os.listdir(BASE_PATH))
        groups, hw_map, fallback = {}, {}, []
        for led in raw:
            try:
                rp = os.path.realpath(os.path.join(BASE_PATH, led, "device"))
                if "devices" in rp:
                    hw_map.setdefault(rp, []).append(led); continue
            except Exception: pass
            fallback.append(led)
        for hw, leds in hw_map.items():
            groups[self._resolve(hw)] = leds
        rgb_p = re.compile(r"^(.*?):(red|green|blue|global)")
        kbd_p = re.compile(r"^(.*?):(capslock|numlock|scrolllock)")
        done  = set()
        for led in fallback:
            if led in done: continue
            rm = rgb_p.match(led); km = kbd_p.match(led)
            if rm:
                pre = rm.group(1)
                m = [l for l in fallback if l.startswith(pre) and
                     any(x in l for x in ("red","green","blue","global"))]
                groups[f"RGB Cihaz ({pre})"] = m; done.update(m)
            elif km:
                pre = km.group(1)
                m = [l for l in fallback if l.startswith(pre) and
                     any(x in l for x in ("capslock","numlock","scrolllock"))]
                groups[f"Klavye Modları ({pre or 'Sistem'})"] = m; done.update(m)
            else:
                groups[f"Cihaz: {led}"] = [led]; done.add(led)
        return groups

    def _resolve(self, hw_path):
        base = os.path.basename(hw_path)
        bl   = base.lower()
        par  = os.path.basename(os.path.dirname(hw_path)).lower()
        full = hw_path.lower()
        for vid, brand in GAMEPAD_DB.items():
            if vid in full:
                suf = base.split(".")[-1] if "." in base else base[:10]
                return f"{brand} ({suf})"
        for kw, lbl in [
            ("playstation","PlayStation Kolu"), ("sony","PlayStation Kolu"),
            ("xbox","Xbox Kolu"),               ("microsoft","Xbox Kolu"),
            ("nintendo","Nintendo Kolu"),        ("steam","Steam Controller"),
            ("valve","Steam Controller"),        ("8bitdo","8BitDo Kolu"),
            ("razer","Razer Kolu"),              ("logitech","Logitech Kolu"),
        ]:
            if kw in bl or kw in par:
                suf = base.split(".")[-1] if "." in base else base[:10]
                return f"{lbl} ({suf})"
        if "input" in bl:
            return f"Klavye / Giriş Cihazı ({base})"
        return base

    def _clean(self, raw):
        p = raw.split(":")[-1] if ":" in raw else raw
        return p.replace("_", " ").title()


if __name__ == "__main__":
    app = GridLEDApp()
    app.run(sys.argv)