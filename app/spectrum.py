"""Mouse and keyboard input for a continuous spectrum track."""

import tkinter as tk


def mix(left, right, amount):
    first = bytes.fromhex(left[1:])
    last = bytes.fromhex(right[1:])
    rgb = (round(a + (b - a) * amount) for a, b in zip(first, last))
    return "#{:02x}{:02x}{:02x}".format(*rgb)


class Spectrum(tk.Canvas):
    def __init__(self, parent, command):
        super().__init__(parent, height=31, width=220, background="#ffffff",
                         highlightthickness=1, highlightbackground="#ffffff",
                         highlightcolor="#6475a1", takefocus=True)
        self.command = command
        self.minimum, self.maximum, self.step = 0, 100, 1
        self.value = 0
        self.stops = ("#dedfe5", "#8d8fa0")
        self.enabled = False
        self.bind("<Configure>", self._draw)
        self.bind("<Button-1>", self._pointer)
        self.bind("<B1-Motion>", self._pointer)
        self.bind("<Left>", lambda event: self._pick(self.value - self.step))
        self.bind("<Right>", lambda event: self._pick(self.value + self.step))
        self.bind("<Home>", lambda event: self._pick(self.minimum))
        self.bind("<End>", lambda event: self._pick(self.maximum))

    def set_range(self, minimum, maximum, step=1):
        self.minimum, self.maximum, self.step = minimum, maximum, step

    def set_value(self, value):
        self.value = max(self.minimum, min(self.maximum, value))
        self._draw_thumb()

    def set_enabled(self, enabled):
        if self.enabled != enabled:
            self.enabled = enabled
            self.configure(cursor="hand2" if enabled else "", takefocus=enabled)
            self._draw()

    def set_gradient(self, stops):
        if self.stops != stops:
            self.stops = stops
            self._draw()

    def _bounds(self):
        return 10, max(11, self.winfo_width() - 11)

    def _color_at(self, fraction):
        section = fraction * (len(self.stops) - 1)
        index = min(int(section), len(self.stops) - 2)
        return mix(self.stops[index], self.stops[index + 1], section - index)

    def _draw(self, _event=None):
        self.delete("track")
        left, right = self._bounds()
        steps = min(144, right - left)
        for i in range(steps):
            start = left + round(i * (right - left) / steps)
            end = left + round((i + 1) * (right - left) / steps)
            color = self._color_at(i / max(1, steps - 1))
            if not self.enabled:
                color = mix(color, "#ffffff", 0.65)
            self.create_rectangle(start, 11, end, 22, fill=color, outline="", tags="track")
        self._draw_thumb()

    def _draw_thumb(self):
        self.delete("thumb")
        left, right = self._bounds()
        fraction = (self.value - self.minimum) / max(1, self.maximum - self.minimum)
        x = left + fraction * (right - left)
        self.create_oval(x - 8, 8, x + 8, 25, fill="#ffffff",
                         outline="#23242c" if self.enabled else "#b4b5bd", width=2, tags="thumb")

    def _pointer(self, event):
        if self.enabled:
            self.focus_set()
            left, right = self._bounds()
            fraction = (event.x - left) / (right - left)
            self._pick(self.minimum + fraction * (self.maximum - self.minimum))

    def _pick(self, value):
        if self.enabled:
            snapped = self.minimum + round((value - self.minimum) / self.step) * self.step
            self.set_value(snapped)
            self.command(self.value)
        return "break"
