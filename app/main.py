"""Windows desktop controls for the smart lamp."""

from datetime import datetime
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, ttk

from lamp import LampError, LanLamp, load_lamps


PAPER = "#f3f3ed"
WHITE = "#ffffff"
INK = "#172822"
MUTED = "#53645d"
LINE = "#dce3dc"
SIDEBAR = "#132b24"
SIDEBAR_TEXT = "#b7cec2"
GREEN = "#1d5d49"
PALE_GREEN = "#e6efe9"
AMBER = "#e4aa48"
PALE_AMBER = "#fff1d7"


def label(parent, text, *, background=PAPER, color=INK, size=11, bold=False, **options):
    return tk.Label(
        parent, text=text, bg=background, fg=color, anchor="w", justify="left",
        font=("Segoe UI", size, "bold" if bold else "normal"), **options,
    )


def button(parent, text, command, *, primary=False, sidebar=False):
    background = GREEN if primary else "#28483d" if sidebar else PALE_GREEN
    foreground = WHITE if primary or sidebar else INK
    return tk.Button(
        parent, text=text, command=command, bg=background, fg=foreground,
        activebackground="#36785f" if primary or sidebar else "#d6e7dc",
        activeforeground=foreground, disabledforeground="#7e8b84",
        font=("Segoe UI", 10, "bold"), relief="flat", borderwidth=0,
        padx=14, pady=7, cursor="hand2", highlightthickness=1,
        highlightbackground=background, highlightcolor=AMBER,
    )


class LampWindow:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.path = Path.home() / "devices.json"
        self.lamps = []
        self.status = None
        self.busy = False
        self.results = SimpleQueue()
        self.level = tk.IntVar(root, value=50)
        self.last_checked = None

        root.title("Smart Lamp Control")
        root.geometry("950x610")
        root.minsize(800, 580)
        root.configure(bg=PAPER)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)
        style = ttk.Style(root)
        style.configure("Lamp.TCombobox", padding=6)
        self._build_sidebar()
        self._build_dashboard()
        root.bind("<F5>", lambda event: self.refresh())
        root.after_idle(self.reload_devices)

    def _build_sidebar(self):
        sidebar = tk.Frame(self.root, bg=SIDEBAR, width=280)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.pack_propagate(False)
        label(sidebar, "Smart Lamp\nControl", background=SIDEBAR, color=WHITE,
              size=24, bold=True).pack(fill="x", padx=24, pady=(34, 8))
        label(sidebar, "Local Wi-Fi control", background=SIDEBAR, color=SIDEBAR_TEXT).pack(
            fill="x", padx=25, pady=(0, 29))
        tk.Frame(sidebar, bg="#355348", height=1).pack(fill="x", padx=25)

        label(sidebar, "Bulb", background=SIDEBAR, color=WHITE, bold=True).pack(
            fill="x", padx=25, pady=(23, 7))
        self.device = ttk.Combobox(sidebar, state="disabled", style="Lamp.TCombobox",
                                   font=("Segoe UI", 10), width=24)
        self.device.pack(fill="x", padx=25)
        self.device.bind("<<ComboboxSelected>>", lambda event: self.refresh())

        label(sidebar, "TinyTuya export", background=SIDEBAR, color=WHITE, bold=True).pack(
            fill="x", padx=25, pady=(30, 5))
        self.file_label = label(sidebar, "devices.json", background=SIDEBAR,
                                color=SIDEBAR_TEXT, size=10, wraplength=225)
        self.file_label.pack(fill="x", padx=25, pady=(0, 11))
        self.open_button = button(sidebar, "Open device file…", self.open_devices, sidebar=True)
        self.open_button.pack(fill="x", padx=25, pady=(0, 7))
        self.reload_button = button(sidebar, "Reload devices", self.reload_devices, sidebar=True)
        self.reload_button.pack(fill="x", padx=25)

    def _build_dashboard(self):
        main = tk.Frame(self.root, bg=PAPER, padx=30, pady=24)
        main.grid(row=0, column=1, sticky="nsew")
        main.columnconfigure(0, weight=1)
        heading = tk.Frame(main, bg=PAPER)
        heading.grid(row=0, column=0, sticky="ew", pady=(0, 15))
        heading.columnconfigure(0, weight=1)
        label(heading, "Lamp controls", size=24, bold=True).grid(row=0, column=0, sticky="w")
        self.refresh_button = button(heading, "Refresh", self.refresh)
        self.refresh_button.grid(row=0, column=1, sticky="e")

        power = tk.Frame(main, bg=WHITE, padx=20, pady=18, highlightbackground=LINE,
                         highlightthickness=1)
        power.grid(row=1, column=0, sticky="ew", pady=(0, 13))
        power.columnconfigure(0, weight=1)
        label(power, "Power", background=WHITE, color=MUTED, bold=True).grid(
            row=0, column=0, sticky="w")
        self.power_label = label(power, "Unknown", background=WHITE, size=32, bold=True)
        self.power_label.grid(row=1, column=0, sticky="w")
        self.mode_label = label(power, "Mode unavailable", background=WHITE, color=MUTED)
        self.mode_label.grid(row=2, column=0, sticky="w", pady=(1, 11))
        self.icon = tk.Canvas(power, width=77, height=77, bg=WHITE, highlightthickness=0)
        self.icon.grid(row=0, column=1, rowspan=3, sticky="ne")
        self.icon.create_oval(3, 3, 73, 73, fill=PALE_GREEN, outline="", tags="disc")
        self.icon.create_arc(21, 22, 55, 56, start=115, extent=310, style="arc",
                             width=3, outline=MUTED, tags="symbol")
        self.icon.create_line(38, 18, 38, 38, fill=MUTED, width=3,
                              capstyle="round", tags="stem")

        controls = tk.Frame(power, bg=WHITE)
        controls.grid(row=3, column=0, columnspan=2, sticky="ew")
        controls.columnconfigure((0, 1), weight=1, uniform="controls")
        self.on_button = button(controls, "Turn on", lambda: self.change_power(True), primary=True)
        self.on_button.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        self.off_button = button(controls, "Turn off", lambda: self.change_power(False))
        self.off_button.grid(row=0, column=1, sticky="ew", padx=(5, 0))

        brightness = tk.Frame(main, bg=WHITE, padx=20, pady=15, highlightbackground=LINE,
                              highlightthickness=1)
        brightness.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        brightness.columnconfigure(0, weight=1)
        label(brightness, "White brightness", background=WHITE, bold=True).grid(
            row=0, column=0, sticky="w")
        self.level_label = label(brightness, "—", background=WHITE, size=15, bold=True)
        self.level_label.grid(row=0, column=1, sticky="e")
        self.slider = tk.Scale(
            brightness, orient="horizontal", from_=1, to=100, resolution=1, showvalue=False,
            variable=self.level, command=self._slider_changed, bg=WHITE, fg=INK,
            activebackground=GREEN, troughcolor=PALE_GREEN, highlightthickness=0,
            borderwidth=0, sliderrelief="flat", sliderlength=20,
        )
        self.slider.grid(row=1, column=0, sticky="ew", padx=(0, 13), pady=(10, 0))
        self.apply_button = button(brightness, "Apply", self.change_brightness)
        self.apply_button.grid(row=1, column=1, sticky="e", pady=(9, 0))
        self.brightness_hint = label(brightness, "Available while the bulb is on in white mode.",
                                     background=WHITE, color=MUTED, size=9)
        self.brightness_hint.grid(row=2, column=0, columnspan=2, sticky="w", pady=(7, 0))

        self.feedback = label(main, "Loading devices…", color=MUTED, size=10, wraplength=490)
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
        self.file_label.configure(text=self.path.name)
        self.status = None
        self.last_checked = None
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

    def change_power(self, on):
        self._start("Switching the bulb…", lambda lamp: lamp.set_power(on))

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
        self.last_checked = datetime.now().strftime("%H:%M:%S")
        self._render(f"Status confirmed over Wi-Fi at {self.last_checked}.")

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
        self.mode_label.configure(text=f"Mode: {mode.capitalize()}" if mode else "Mode unavailable")
        self.icon.itemconfigure("disc", fill=PALE_AMBER if lamp_on else PALE_GREEN)
        self.icon.itemconfigure("symbol", outline="#82551d" if lamp_on else MUTED)
        self.icon.itemconfigure("stem", fill="#82551d" if lamp_on else MUTED)
        self.device.configure(state="readonly" if available else "disabled")
        self.open_button.configure(state="disabled" if self.busy else "normal")
        self.reload_button.configure(state="disabled" if self.busy else "normal")
        self.refresh_button.configure(state="normal" if available else "disabled")
        self.on_button.configure(state="normal" if available and known and not lamp_on else "disabled")
        self.off_button.configure(state="normal" if available and lamp_on else "disabled")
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
