"""Render the lamp preview at the window's pixel resolution."""

from math import hypot
import tkinter as tk

from spectrum import mix


class ColorPreview(tk.Canvas):
    def __init__(self, parent, background: str):
        super().__init__(parent, width=162, height=156, bg=background, highlightthickness=0)
        diameter = 110
        self.image = tk.PhotoImage(master=self, width=diameter, height=diameter)
        self.create_image(81, 78, image=self.image)
        self._color = None

        # Cache edge coverage. Dragging a slider only changes the palette.
        center = (diameter - 1) / 2
        radius = (diameter - 2) / 2
        self._rows = []
        for y in range(diameter):
            row = []
            for x in range(diameter):
                distance = hypot(x - center, y - center)
                row.append((_coverage(radius, distance), _coverage(radius - 1.5, distance)))
            self._rows.append(row)
        self._edge_colors = {coverage: mix(background, "#ffffff", coverage / 32)
                             for coverage in range(33)}
        self._levels = {level for row in self._rows for level in row}
        self.show("#e3e4e9")

    def show(self, color: str):
        if color == self._color:
            return
        palette = {
            (outer, inner): mix(self._edge_colors[outer], color, inner / 32)
            for outer, inner in self._levels
        }
        self.image.put(" ".join(
            "{" + " ".join(palette[level] for level in row) + "}" for row in self._rows
        ))
        self._color = color


def _coverage(radius: float, distance: float) -> int:
    return min(32, max(0, round((radius + 0.5 - distance) * 32)))
