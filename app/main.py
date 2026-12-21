"""Windows desktop controls for the smart lamp."""

from datetime import datetime
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, ttk

from lamp import ColorSetting, LampError, LanLamp, load_lamps
from spectrum import Spectrum, mix


PAPER = "#f3f3f6"
WHITE = "#ffffff"
INK = "#22232b"
MUTED = "#606171"
LINE = "#dedfe5"
BUTTON = "#eeeeF3"
FOCUS = "#6475a1"
WHITE_SPECTRUM = ("#fac079", "#fff7e7", "#c3ddff")
HUE_SPECTRUM = ("#eb3434", "#ebeb34", "#34eb34", "#34ebeb",
                "#3434eb", "#eb34eb", "#eb3434")
LEVEL_SPECTRUM = ("#dedfe6", "#454752")


def label(parent, text, *, background=WHITE, color=INK, size=11, bold=False):
    return tk.Label(
        parent, text=text, bg=background, fg=color, anchor="w", justify="left",
        font=("Segoe UI", size, "bold" if bold else "normal"),
    )


def button(parent, text, command, *, primary=False):
    widget = tk.Button(
        parent, text=text, command=command, disabledforeground="#878894",
        font=("Segoe UI", 10, "bold"), relief="flat", borderwidth=0,
        padx=14, pady=6, cursor="hand2", highlightthickness=1,
        highlightcolor=FOCUS,
    )
    _button_style(widget, primary)
    return widget


def _button_style(widget, primary):
    fill, text = (INK, WHITE) if primary else (BUTTON, INK)
    widget.configure(bg=fill, fg=text, highlightbackground=fill,
                     activebackground="#3d3f4c" if primary else LINE, activeforeground=text)


def rgb_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def white_preview(temperature):
    position = temperature / 50
    index = min(1, int(position))
    return mix(WHITE_SPECTRUM[index], WHITE_SPECTRUM[index + 1], position - index)


class LampWindow:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.path = Path.home() / "devices.json"
        self.lamps = []
        self.status = None
        self.busy = False
        self.results = SimpleQueue()
        self.mode = "white"
        self.temperature = 50
        self.white_level = 50
        self.hue, self.saturation, self.color_level = 235, 760, 420

        root.title("Smart Lamp Control")
        root.geometry("780x493")
        root.minsize(670, 480)
        root.configure(bg=PAPER)
        ttk.Style(root).configure("Lamp.TCombobox", padding=5)
        self._build_dashboard()
        self._render("Loading devices…")
        root.bind("<F5>", lambda event: self.refresh())
        root.after_idle(self.reload_devices)

    def _build_dashboard(self):
        main = tk.Frame(self.root, bg=PAPER, padx=24, pady=20)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)

        heading = tk.Frame(main, bg=PAPER)
        heading.grid(row=0, column=0, sticky="ew", pady=(0, 13))
        heading.columnconfigure(0, weight=1)
        label(heading, "Smart Lamp Control", background=PAPER, size=23, bold=True).grid(
            row=0, column=0, sticky="w")
        self.refresh_button = button(heading, "Refresh", self.refresh)
        self.refresh_button.grid(row=0, column=1, padx=(0, 7))
        self.setup_button = tk.Menubutton(
            heading, text="Setup ▾", bg=BUTTON, fg=INK, relief="flat", borderwidth=0,
            font=("Segoe UI", 10, "bold"), padx=14, pady=6, takefocus=True,
            highlightthickness=1, highlightbackground=BUTTON, highlightcolor=FOCUS,
            activebackground=LINE, activeforeground=INK, disabledforeground="#878894",
        )
        self.setup_button.grid(row=0, column=2)
        self.setup_menu = tk.Menu(self.setup_button, tearoff=False)
        self.setup_menu.add_command(label="devices.json", state="disabled")
        self.setup_menu.add_separator()
        self.setup_menu.add_command(label="Open device file…", command=self.open_devices)
        self.setup_menu.add_command(label="Reload devices", command=self.reload_devices)
        self.setup_button.configure(menu=self.setup_menu)

        device_row = tk.Frame(main, bg=PAPER)
        device_row.grid(row=1, column=0, sticky="ew", pady=(0, 13))
        device_row.columnconfigure(1, weight=1)
        label(device_row, "Bulb", background=PAPER, color=MUTED, bold=True).grid(
            row=0, column=0, padx=(0, 13))
        self.device = ttk.Combobox(device_row, state="disabled", style="Lamp.TCombobox",
                                   font=("Segoe UI", 10))
        self.device.grid(row=0, column=1, sticky="ew")
        self.device.bind("<<ComboboxSelected>>", self.select_device)

        panel = tk.Frame(main, bg=WHITE, padx=15, pady=14,
                         highlightbackground=LINE, highlightthickness=1)
        panel.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        panel.columnconfigure(2, weight=1)
        self._build_preview(panel)
        tk.Frame(panel, bg=LINE, width=1).grid(row=0, column=1, sticky="ns", padx=(16, 19))
        self._build_editor(panel)

        self.feedback = label(main, "", background=PAPER, color=MUTED, size=10)
        self.feedback.configure(wraplength=590)
        self.feedback.grid(row=3, column=0, sticky="ew")

    def _build_preview(self, panel):
        preview = tk.Frame(panel, bg=WHITE)
        preview.grid(row=0, column=0, sticky="n")
        label(preview, "Preview", color=MUTED, size=10, bold=True).pack(anchor="w", pady=(1, 8))
        self.swatch = tk.Canvas(preview, width=162, height=156, bg=PAPER, highlightthickness=0)
        self.swatch.pack()
        self.swatch.create_oval(27, 24, 135, 132, fill="#eeeeF3",
                                outline="#ffffff", width=2, tags="color")
        self.lamp_state = label(preview, "Unknown", size=11, bold=True)
        self.lamp_state.pack(anchor="w", pady=(11, 6))
        self.power_button = button(preview, "Turn on", self.toggle_power, primary=True)
        self.power_button.pack(fill="x")

    def _build_editor(self, panel):
        editor = tk.Frame(panel, bg=WHITE)
        editor.grid(row=0, column=2, sticky="nsew")
        editor.columnconfigure(0, weight=1)
        tabs = tk.Frame(editor, bg=WHITE)
        tabs.grid(row=0, column=0, sticky="ew", pady=(0, 11))
        self.white_tab = button(tabs, "White", lambda: self.select_mode("white"))
        self.color_tab = button(tabs, "Color", lambda: self.select_mode("colour"))
        self.white_tab.pack(side="left", padx=(0, 6))
        self.color_tab.pack(side="left")

        _, self.spectrum_title, self.spectrum_value, self.spectrum = self._track_row(
            editor, 1, "Color temperature", self.change_spectrum)
        self.endpoints = tk.Frame(editor, bg=WHITE)
        self.endpoints.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        label(self.endpoints, "Warm", color=MUTED, size=9).pack(side="left", padx=(9, 0))
        label(self.endpoints, "Cool", color=MUTED, size=9).pack(side="right", padx=(0, 9))

        self.sat_row, _, self.sat_value, self.sat_track = self._track_row(
            editor, 3, "Saturation", self.change_saturation)
        _, _, self.level_value, self.level_track = self._track_row(
            editor, 4, "Brightness", self.change_level)
        self.apply_button = button(editor, "Apply", self.apply_light, primary=True)
        self.apply_button.grid(row=5, column=0, sticky="e", pady=(9, 0))

    @staticmethod
    def _track_row(editor, row, title, command):
        frame = tk.Frame(editor, bg=WHITE)
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 3))
        frame.columnconfigure(0, weight=1)
        name = label(frame, title, size=10, bold=True)
        name.grid(row=0, column=0, sticky="w")
        value = label(frame, "—", color=MUTED, size=10)
        value.grid(row=0, column=1, sticky="e")
        track = Spectrum(frame, command)
        track.grid(row=1, column=0, columnspan=2, sticky="ew")
        return frame, name, value, track

    def _selected(self):
        index = self.device.current()
        return self.lamps[index] if 0 <= index < len(self.lamps) else None

    def open_devices(self):
        file = filedialog.askopenfilename(
            parent=self.root, title="Open TinyTuya device file", initialdir=self.path.parent,
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if file:
            self.path = Path(file)
            self.reload_devices()

    def reload_devices(self):
        if self.busy:
            return
        previous = self._selected()
        self.setup_menu.entryconfigure(0, label=self.path.name)
        self.status = None
        try:
            self.lamps = load_lamps(self.path)
        except LampError as error:
            self.lamps = []
            self.device.configure(values=())
            self.device.set("")
            self._render(str(error), failed=True)
            return
        names = [lamp.name for lamp in self.lamps]
        labels = [f"{name} ({i + 1})" if names.count(name) > 1 else name
                  for i, name in enumerate(names)]
        self.device.configure(values=labels)
        selected = next((i for i, lamp in enumerate(self.lamps)
                         if previous and previous.device_id == lamp.device_id), 0)
        self.device.current(selected)
        self.refresh()

    def select_device(self, _event):
        self.status = None
        self.refresh()

    def refresh(self):
        self._start("Reading lamp status…", lambda lamp: lamp.read())

    def toggle_power(self):
        if self.status is not None:
            on = not self.status.on
            self._start("Switching the bulb…", lambda lamp: lamp.set_power(on))

    def select_mode(self, mode):
        self.mode = mode
        self._render_editor()

    def change_spectrum(self, value):
        if self.mode == "white":
            self.temperature = value
        else:
            self.hue = value
        self._update_preview()

    def change_saturation(self, value):
        self.saturation = value
        self._update_preview()

    def change_level(self, value):
        if self.mode == "white":
            self.white_level = value
        else:
            self.color_level = value
        self._update_preview()

    def _draft_color(self):
        return ColorSetting(self.hue, self.saturation, self.color_level)

    def _white_changes(self):
        config = self._selected()
        changes = {}
        for name, percent in (("temperature", self.temperature), ("brightness", self.white_level)):
            limits = getattr(config, name)
            current = getattr(self.status, name)
            if limits and (current is None or limits.percent(current) != percent):
                changes[name] = percent
        return changes

    def _can_edit(self):
        config = self._selected()
        return bool(self.status and self.status.on and config and config.mode_point and not self.busy)

    def _has_changes(self):
        if self.mode == "colour":
            return self.status.mode != self.mode or self._draft_color() != self.status.hsv
        return self.status.mode != self.mode or bool(self._white_changes())

    def apply_light(self):
        if not self._can_edit() or not self._has_changes():
            return
        if self.mode == "white":
            changes = self._white_changes()
            self._start("Applying white light…", lambda lamp: lamp.set_white(**changes))
        else:
            color = self._draft_color()
            self._start("Applying color…", lambda lamp: lamp.set_hsv(color))

    def _start(self, message, operation):
        config = self._selected()
        if self.busy or config is None:
            return
        self.busy = True
        self._render(message)

        def work():
            try:
                self.results.put((operation(LanLamp(config)), None))
            except LampError as error:
                self.results.put((None, str(error)))
            except Exception:
                self.results.put((None, "Could not communicate with the bulb. Check Wi-Fi and refresh."))

        Thread(target=work, daemon=True).start()
        self.root.after(40, self._finish)

    def _finish(self):
        try:
            self.status, error = self.results.get_nowait()
        except Empty:
            self.root.after(40, self._finish)
            return
        self.busy = False
        if self.status is None:
            self._render(error, failed=True)
            return
        config = self._selected()
        self.mode = "colour" if self.status.mode == "colour" and config.color_point else "white"
        self.temperature = (
            config.temperature.percent(self.status.temperature)
            if config.temperature and self.status.temperature is not None else 50
        )
        self.white_level = (
            config.brightness.percent(self.status.brightness)
            if config.brightness and self.status.brightness is not None else 50
        )
        hsv = self.status.hsv or ColorSetting(235, 760, 420)
        self.hue, self.saturation, self.color_level = hsv.hue, hsv.saturation, max(10, hsv.brightness)
        self._render(f"Confirmed over Wi-Fi at {datetime.now():%H:%M:%S}")

    def _render(self, message, *, failed=False):
        known = self.status is not None
        lamp_on = known and self.status.on
        if lamp_on:
            mode = {"white": "White", "colour": "Color", "scene": "Scene", "music": "Music"}.get(
                self.status.mode, ""
            )
            state = f"On · {mode}" if mode else "On"
        else:
            state = "Off" if known else "Unavailable"
        self.lamp_state.configure(text=state)
        self.device.configure(state="readonly" if self.lamps and not self.busy else "disabled")
        self.setup_button.configure(state="disabled" if self.busy else "normal")
        self.refresh_button.configure(state="normal" if self._selected() and not self.busy else "disabled")
        self.power_button.configure(
            text="Turn off" if lamp_on else "Turn on",
            state="normal" if known and not self.busy else "disabled",
        )
        self._render_editor()
        self.feedback.configure(text=message, fg="#a23d29" if failed else MUTED)

    def _render_editor(self):
        config = self._selected()
        available = self._can_edit()
        white = self.mode == "white"
        _button_style(self.white_tab, white)
        _button_style(self.color_tab, not white)
        self.white_tab.configure(state="normal" if available else "disabled")
        self.color_tab.configure(state="normal" if available and config.color_point else "disabled")

        if white:
            self.spectrum_title.configure(text="Color temperature")
            self.spectrum.set_range(0, 100)
            self.spectrum.set_gradient(WHITE_SPECTRUM)
            self.spectrum.set_value(self.temperature)
            self.spectrum.set_enabled(bool(available and config.temperature))
            self.endpoints.grid()
            self.sat_row.grid_remove()
            minimum = config.brightness.percent(config.brightness.minimum) if config and config.brightness else 1
            self.level_track.set_range(minimum, 100)
            self.level_track.set_value(self.white_level)
        else:
            self.spectrum_title.configure(text="Hue")
            self.spectrum.set_range(0, 359)
            self.spectrum.set_gradient(HUE_SPECTRUM)
            self.spectrum.set_value(self.hue)
            self.spectrum.set_enabled(available)
            self.endpoints.grid_remove()
            self.sat_row.grid()
            self.sat_track.set_range(0, 1000, 10)
            self.sat_track.set_value(self.saturation)
            self.sat_track.set_enabled(available)
            self.level_track.set_range(10, 1000, 10)
            self.level_track.set_value(self.color_level)
        self.level_track.set_gradient(LEVEL_SPECTRUM)
        self.level_track.set_enabled(bool(available and (not white or config.brightness)))
        self._update_preview()

    def _update_preview(self):
        config = self._selected()
        white = self.mode == "white"
        on = bool(self.status and self.status.on)
        if white:
            preview = mix("#636471", white_preview(self.temperature), 0.45 + 0.55 * self.white_level / 100)
            self.spectrum_value.configure(text=f"{self.temperature}%" if on and config.temperature else "—")
            self.level_value.configure(text=f"{self.white_level}%" if on and config.brightness else "—")
        else:
            color = self._draft_color()
            preview = rgb_hex(color.rgb())
            vivid = rgb_hex(ColorSetting(color.hue, 1000, 1000).rgb())
            self.sat_track.set_gradient(("#eeeeF3", vivid))
            self.spectrum_value.configure(text=f"{color.hue}°" if on else "—")
            self.sat_value.configure(text=f"{color.saturation / 10:g}%" if on else "—")
            self.level_value.configure(text=f"{color.brightness / 10:g}%" if on else "—")
        self.swatch.itemconfigure("color", fill=preview if on else "#e3e4e9")
        self.apply_button.configure(state="normal" if self._can_edit() and self._has_changes() else "disabled")


def main():
    root = tk.Tk()
    LampWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
