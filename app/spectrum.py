"""Anti-aliased spectrum tracks with fine pointer and keyboard control."""

from math import hypot
import tkinter as tk


BACKGROUND = "#ffffff"
THUMB_RADIUS = 9
THUMB_SIZE = THUMB_RADIUS * 2 + 3
THUMB_CENTER = THUMB_SIZE // 2
TRACK_RADIUS = 4
CENTER_Y = 16


def mix(left, right, amount):
    first = bytes.fromhex(left[1:])
    last = bytes.fromhex(right[1:])
    rgb = (round(a + (b - a) * amount) for a, b in zip(first, last))
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def _coverage(radius, distance):
    return max(0, min(1, radius + 0.5 - distance))


def _image_rows(rows):
    return " ".join("{" + " ".join(row) + "}" for row in rows)


def _thumb_coverage(x, y):
    distance = hypot(x - THUMB_CENTER, y - THUMB_CENTER)
    return _coverage(THUMB_RADIUS, distance), _coverage(THUMB_RADIUS - 1.5, distance)


# The knob is composited over the track, including its partially covered edge pixels.
_THUMB_MASK = tuple(
    tuple(_thumb_coverage(x, y) for x in range(THUMB_SIZE))
    for y in range(THUMB_SIZE)
)


class Spectrum(tk.Canvas):
    def __init__(self, parent, command):
        super().__init__(parent, height=31, width=220, background=BACKGROUND,
                         highlightthickness=1, highlightbackground=BACKGROUND,
                         highlightcolor="#6475a1", takefocus=False)
        self.command = command
        self.minimum, self.maximum, self.step = 0, 100, 1
        self.value = 0
        self.stops = ("#dedfe5", "#8d8fa0")
        self.enabled = False

        self._track = tk.PhotoImage(master=self)
        self._thumb = tk.PhotoImage(master=self, width=THUMB_SIZE, height=THUMB_SIZE)
        self.create_image(0, 0, image=self._track, anchor="nw")
        self._thumb_item = self.create_image(0, 0, image=self._thumb, anchor="nw")
        self._pixels = ()
        self._thumb_x = None
        self._paint_pending = False
        self._drag_fraction = None

        self.bind("<Configure>", self._schedule_paint)
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._pointer)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Left>", lambda event: self._pick(self.value - self.step))
        self.bind("<Right>", lambda event: self._pick(self.value + self.step))
        self.bind("<Home>", lambda event: self._pick(self.minimum))
        self.bind("<End>", lambda event: self._pick(self.maximum))

    def set_range(self, minimum, maximum, step=1):
        self.minimum, self.maximum, self.step = minimum, maximum, step
        self._drag_fraction = None

    def set_value(self, value):
        self.value = max(self.minimum, min(self.maximum, value))
        self._move_thumb()

    def set_enabled(self, enabled):
        if self.enabled != enabled:
            self.enabled = enabled
            if not enabled:
                self._drag_fraction = None
            self.configure(cursor="hand2" if enabled else "", takefocus=enabled)
            self._schedule_paint()

    def set_gradient(self, stops):
        if self.stops != stops:
            self.stops = stops
            self._schedule_paint()

    @staticmethod
    def _bounds(width):
        left = THUMB_CENTER + 1
        return left, max(left + 1, width - left - 1)

    def _color_at(self, fraction):
        section = fraction * (len(self.stops) - 1)
        index = min(int(section), len(self.stops) - 2)
        color = mix(self.stops[index], self.stops[index + 1], section - index)
        return color if self.enabled else mix(color, BACKGROUND, 0.65)

    def _schedule_paint(self, _event=None):
        if not self._paint_pending:
            self._paint_pending = True
            self.after_idle(self._paint)

    def _paint(self):
        self._paint_pending = False
        width, height = self.winfo_width(), self.winfo_height()
        if width < 2 * THUMB_SIZE or height < CENTER_Y + THUMB_CENTER + 1:
            return
        left, right = self._bounds(width)
        count = right - left + 1
        gradient = tuple(self._color_at(i / (count - 1)) for i in range(count))
        empty = (BACKGROUND,) * width
        pixels = [empty] * height
        left_cap, right_cap = left + TRACK_RADIUS, right - TRACK_RADIUS
        for y in range(CENTER_Y - TRACK_RADIUS, CENTER_Y + TRACK_RADIUS + 1):
            dy = y - CENTER_Y
            row = list(empty)
            for x in range(left, right + 1):
                dx = x - max(left_cap, min(right_cap, x))
                alpha = _coverage(TRACK_RADIUS, hypot(dx, dy))
                if alpha > 0:
                    color = gradient[x - left]
                    row[x] = color if alpha == 1 else mix(BACKGROUND, color, alpha)
            pixels[y] = row
        self._pixels = pixels
        self._track.configure(width=width, height=height)
        self._track.put(_image_rows(pixels))
        self._thumb_x = None
        self._move_thumb()

    def _move_thumb(self):
        if not self._pixels:
            return
        left, right = self._bounds(len(self._pixels[0]))
        fraction = self._drag_fraction
        if fraction is None:
            fraction = (self.value - self.minimum) / max(1, self.maximum - self.minimum)
        x = round(left + fraction * (right - left)) - THUMB_CENTER
        if x == self._thumb_x:
            return
        top = CENTER_Y - THUMB_CENTER
        stroke = "#282a34" if self.enabled else "#b4b5bd"
        rows = []
        for y, mask_row in enumerate(_THUMB_MASK):
            row = []
            for below, (edge, fill) in zip(self._pixels[top + y][x:x + THUMB_SIZE], mask_row):
                if fill == 1:
                    row.append(BACKGROUND)
                elif edge:
                    border = stroke if edge == 1 else mix(below, stroke, edge)
                    row.append(mix(border, BACKGROUND, fill) if fill else border)
                else:
                    row.append(below)
            rows.append(row)
        self._thumb.put(_image_rows(rows))
        self.coords(self._thumb_item, x, top)
        self._thumb_x = x

    def _press(self, event):
        if self.enabled:
            self.focus_set()
            return self._pointer(event)

    def _pointer(self, event):
        if self.enabled:
            left, right = self._bounds(self.winfo_width())
            self._drag_fraction = max(0, min(1, (event.x - left) / (right - left)))
            return self._pick(self.minimum + self._drag_fraction * (self.maximum - self.minimum))

    def _release(self, _event):
        self._drag_fraction = None
        self._move_thumb()

    def _pick(self, value):
        if self.enabled:
            previous = self.value
            self.set_value(round(value))
            if self.value != previous:
                self.command(self.value)
        return "break"
