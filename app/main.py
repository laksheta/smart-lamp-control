"""Windows desktop controls for the smart lamp."""

from datetime import datetime
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
import tkinter as tk
from tkinter import colorchooser, filedialog, ttk

from lamp import LampError, LanLamp, load_lamps


PAPER = "#f4f4f5"
WHITE = "#ffffff"
INK = "#202127"
MUTED = "#62636d"
LINE = "#dddddf"
BUTTON = "#ebebee"
FOCUS = "#5376bd"


def label(parent, text, *, background=PAPER, color=INK, size=11, bold=False, **options):
    return tk.Label(
        parent, text=text, bg=background, fg=color, anchor="w", justify="left",
        font=("Segoe UI", size, "bold" if bold else "normal"), **options,
    )


def button(parent, text, command, *, primary=False):
    background = INK if primary else BUTTON
    foreground = WHITE if primary else INK
    return tk.Button(
        parent, text=text, command=command, bg=background, fg=foreground,
        activebackground="#383a43" if primary else "#dddddf",
        activeforeground=foreground, disabledforeground="#898a92",
        font=("Segoe UI", 10, "bold"), relief="flat", borderwidth=0,
        padx=14, pady=6, cursor="hand2", highlightthickness=1,
        highlightbackground=background, highlightcolor=FOCUS,
    )


def rgb_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*rgb)


class LampWindow:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.path = Path.home() / "devices.json"
        self.lamps = []
        self.status = None
        self.busy = False
        self.results = SimpleQueue()
        self.level = tk.IntVar(root, value=50)

        root.title("Smart Lamp Control")
        root.geometry("710x480")
        root.minsize(630, 455)
        root.configure(bg=PAPER)
        style = ttk.Style(root)
        style.configure("Lamp.TCombobox", padding=5)
        self._build_dashboard()
        root.bind("<F5>", lambda event: self.refresh())
        root.after_idle(self.reload_devices)

    def _build_dashboard(self):
        main = tk.Frame(self.root, bg=PAPER, padx=29, pady=23)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)

        heading = tk.Frame(main, bg=PAPER)
        heading.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        heading.columnconfigure(0, weight=1)
        label(heading, "Smart Lamp Control", size=24, bold=True).grid(row=0, column=0, sticky="w")
        self.refresh_button = button(heading, "Refresh", self.refresh)
        self.refresh_button.grid(row=0, column=1, sticky="e", padx=(0, 7))
        self.setup_button = tk.Menubutton(
            heading, text="Setup ▾", bg=BUTTON, fg=INK, relief="flat", borderwidth=0,
            font=("Segoe UI", 10, "bold"), padx=14, pady=6, takefocus=True,
            highlightthickness=1, highlightbackground=BUTTON, highlightcolor=FOCUS,
            activebackground=LINE, activeforeground=INK, disabledforeground="#898a92",
        )
        self.setup_button.grid(row=0, column=2, sticky="e")
        self.setup_menu = tk.Menu(self.setup_button, tearoff=False)
        self.setup_menu.add_command(label="devices.json", state="disabled")
        self.setup_menu.add_separator()
        self.setup_menu.add_command(label="Open device file…", command=self.open_devices)
        self.setup_menu.add_command(label="Reload devices", command=self.reload_devices)
        self.setup_button.configure(menu=self.setup_menu)

        device_row = tk.Frame(main, bg=PAPER)
        device_row.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        device_row.columnconfigure(1, weight=1)
        label(device_row, "Bulb", color=MUTED, bold=True).grid(row=0, column=0, padx=(0, 14))
        self.device = ttk.Combobox(device_row, state="disabled", style="Lamp.TCombobox",
                                   font=("Segoe UI", 10))
        self.device.grid(row=0, column=1, sticky="ew")
        self.device.bind("<<ComboboxSelected>>", lambda event: self.refresh())

        panel = tk.Frame(main, bg=WHITE, padx=19, pady=11, highlightbackground=LINE, highlightthickness=1)
        panel.grid(row=2, column=0, sticky="ew", pady=(0, 11))
        panel.columnconfigure(0, weight=1)

        power = tk.Frame(panel, bg=WHITE)
        power.grid(row=0, column=0, sticky="ew", pady=(0, 11))
        power.columnconfigure(0, weight=1)
        label(power, "Power", background=WHITE, color=MUTED, size=10).grid(row=0, column=0, sticky="w")
        self.power_label = label(power, "Unknown", background=WHITE, size=22, bold=True)
        self.power_label.grid(row=1, column=0, sticky="w")
        self.power_button = button(power, "Turn on", self.toggle_power, primary=True)
        self.power_button.grid(row=0, column=1, rowspan=2, sticky="e")
        tk.Frame(panel, bg=LINE, height=1).grid(row=1, column=0, sticky="ew")

        light = tk.Frame(panel, bg=WHITE)
        light.grid(row=2, column=0, sticky="ew", pady=11)
        light.columnconfigure(0, weight=1)
        label(light, "Light color", background=WHITE, bold=True).grid(row=0, column=0, sticky="w")
        self.swatch = tk.Canvas(light, width=19, height=19, bg=WHITE, highlightthickness=0)
        self.swatch.create_oval(2, 2, 17, 17, fill=BUTTON, outline=LINE, tags="color")
        self.swatch.grid(row=1, column=0, sticky="w")
        self.color_label = label(light, "—", background=WHITE, color=MUTED, size=10)
        self.color_label.grid(row=1, column=0, sticky="w", padx=(24, 0))
        self.white_button = button(light, "White", self.choose_white)
        self.white_button.grid(row=0, column=1, rowspan=2, sticky="e", padx=(0, 7))
        self.color_button = button(light, "Choose color…", self.choose_color)
        self.color_button.grid(row=0, column=2, rowspan=2, sticky="e")
        tk.Frame(panel, bg=LINE, height=1).grid(row=3, column=0, sticky="ew")

        brightness = tk.Frame(panel, bg=WHITE)
        brightness.grid(row=4, column=0, sticky="ew", pady=(11, 2))
        brightness.columnconfigure(0, weight=1)
        label(brightness, "White brightness", background=WHITE, bold=True).grid(
            row=0, column=0, sticky="w")
        self.level_label = label(brightness, "—", background=WHITE, color=MUTED, size=10)
        self.level_label.grid(row=0, column=1, sticky="e", padx=(9, 0))
        self.slider = tk.Scale(
            brightness, orient="horizontal", from_=1, to=100, resolution=1, showvalue=False,
            variable=self.level, command=self._slider_changed, bg=WHITE, fg=INK,
            activebackground=INK, troughcolor=BUTTON, highlightbackground=WHITE,
            highlightcolor=FOCUS, highlightthickness=1, borderwidth=0, sliderrelief="raised",
            sliderlength=16, width=9,
        )
        self.slider.grid(row=1, column=0, sticky="ew", padx=(0, 13))
        self.apply_button = button(brightness, "Apply", self.change_brightness)
        self.apply_button.grid(row=1, column=1, sticky="e")

        self.feedback = label(main, "Loading devices…", color=MUTED, size=10, wraplength=560)
        self.feedback.grid(row=3, column=0, sticky="ew")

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

    def refresh(self):
        self._start("Reading lamp status…", lambda lamp: lamp.read())

    def toggle_power(self):
        if self.status is not None:
            on = not self.status.on
            self._start("Switching the bulb…", lambda lamp: lamp.set_power(on))

    def choose_white(self):
        self._start("Restoring white light…", lambda lamp: lamp.set_white())

    def choose_color(self):
        if self.busy or not self.status or not self.status.on:
            return
        color = self.status.color
        selected, _ = colorchooser.askcolor(
            color=rgb_hex(color) if color is not None else "#527dce",
            parent=self.root, title="Choose lamp color",
        )
        if selected is None:
            return
        rgb = tuple(round(channel) for channel in selected)
        if not any(rgb):
            self._render("Choose a visible color, or use Turn off to darken the bulb.", failed=True)
            return
        self._start("Changing the light color…", lambda lamp: lamp.set_color(rgb))

    def change_brightness(self):
        percent = self.level.get()
        self._start("Setting white brightness…", lambda lamp: lamp.set_brightness(percent))

    def _start(self, message, operation):
        config = self._selected()
        if self.busy or config is None:
            return
        self.busy = True
        self.status = None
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
        config = self._selected()
        if self.status is None:
            self._render(error, failed=True)
            return
        if config.brightness and self.status.brightness is not None:
            self.level.set(config.brightness.percent(self.status.brightness))
        checked_at = datetime.now().strftime("%H:%M:%S")
        self._render(f"Confirmed over Wi-Fi at {checked_at}")

    def _brightness_available(self):
        config = self._selected()
        return bool(self.status and self.status.on and self.status.mode == "white"
                    and self.status.brightness is not None and config and config.brightness)

    def _slider_changed(self, _value):
        if not self._brightness_available():
            self.level_label.configure(text="—")
            self.apply_button.configure(state="disabled")
            return
        self.level_label.configure(text=f"{self.level.get()}%")
        brightness = self._selected().brightness
        changed = self.level.get() != brightness.percent(self.status.brightness)
        self.apply_button.configure(state="normal" if changed else "disabled")

    def _render(self, message, *, failed=False):
        config = self._selected()
        available = bool(config and not self.busy)
        known = self.status is not None
        lamp_on = known and self.status.on
        self.power_label.configure(text="On" if lamp_on else "Off" if known else "Unknown")
        mode = self.status.mode if known else None
        rgb = self.status.color if known else None
        swatch = rgb_hex(rgb) if rgb is not None else WHITE if mode == "white" else BUTTON
        self.swatch.itemconfigure("color", fill=swatch)
        color_text = swatch.upper() if rgb is not None else {
            "white": "White", "colour": "Color", "scene": "Scene", "music": "Music",
        }.get(mode, "—")
        self.color_label.configure(text=color_text)
        self.device.configure(state="readonly" if available else "disabled")
        self.setup_button.configure(state="disabled" if self.busy else "normal")
        self.refresh_button.configure(state="normal" if available else "disabled")
        self.power_button.configure(
            text="Turn off" if lamp_on else "Turn on",
            state="normal" if available and known else "disabled",
        )
        color_available = available and lamp_on and config.color_point
        self.color_button.configure(state="normal" if color_available else "disabled")
        self.white_button.configure(state="normal" if color_available and mode != "white" else "disabled")
        level_available = self._brightness_available()
        if level_available:
            limits = config.brightness
            self.slider.configure(from_=limits.percent(limits.minimum), state="normal")
        else:
            self.slider.configure(state="disabled")
        self._slider_changed(None)
        self.feedback.configure(text=message, fg="#a23d29" if failed else MUTED)


def main():
    root = tk.Tk()
    LampWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
