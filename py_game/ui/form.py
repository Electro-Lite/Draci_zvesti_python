"""Label-and-control rows for settings-style screens.

A row pairs a label on the left with one control on the right. The control's
kind says how it is used: a toggle switch, a segmented choice, a slider, a
dropdown box or a text field. Drawing and hit-testing live here so screens only
describe their rows.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pygame as pg

from py_game.theme import BORDER_HAIRLINE, BORDER_SELECTED, RADIUS, RADIUS_SM, RADIUS_TRACK
from py_game.ui.layout import LayoutMetrics, RectSpec


@dataclass
class FormRow:
    key: str
    label: str
    kind: str  # "toggle", "choice", "slider", "dropdown", "field" or "stepper"
    value: str = ""  # shown by dropdowns, fields, sliders and toggles
    on: bool = False  # toggle state
    choices: tuple[str, ...] = ()  # segment labels of a "choice"
    active: int = 0  # index of the active segment
    fraction: float = 0.0  # slider position, 0..1
    enabled: bool = True  # a disabled row is drawn muted and cannot be clicked


@dataclass
class PlacedRow:
    row: FormRow
    rect: RectSpec  # the whole row
    control: RectSpec  # where the control sits
    parts: dict[str, RectSpec] = field(default_factory=dict)  # clickable regions


def place_rows(
    rows: list[FormRow],
    rects: list[RectSpec],
    metrics: LayoutMetrics,
    control_ratio: float = 0.46,
) -> list[PlacedRow]:
    placed = []
    for row, rect in zip(rows, rects):
        inset = max(3, rect.height // 7)
        control_width = max(150, int(rect.width * control_ratio))
        control = RectSpec(
            rect.right - control_width - metrics.gap,
            rect.y + inset,
            control_width,
            max(1, rect.height - inset * 2),
        )
        if not row.enabled:
            parts = {}
        elif row.kind == "choice":
            count = max(1, len(row.choices))
            width = control.width // count
            parts = {
                f"choice:{index}": RectSpec(
                    control.x + index * width,
                    control.y,
                    width if index < count - 1 else control.width - width * (count - 1),
                    control.height,
                )
                for index in range(count)
            }
        elif row.kind == "slider":
            parts = {"track": RectSpec(control.x, control.y, int(control.width * 0.66), control.height)}
        elif row.kind == "toggle":
            parts = {"switch": control}
        elif row.kind == "stepper":
            side = control.height
            parts = {
                "prev": RectSpec(control.x, control.y, side, control.height),
                "next": RectSpec(control.right - side, control.y, side, control.height),
            }
        else:
            parts = {"box": control}
        placed.append(PlacedRow(row, rect, control, parts))
    return placed


def hit_part(placed: PlacedRow, position: tuple[int, int]) -> str | None:
    """Name of the control region under ``position`` (None for the bare row)."""
    for name, rect in placed.parts.items():
        if rect.contains(position):
            return name
    return None


def slider_fraction(placed: PlacedRow, position: tuple[int, int]) -> float:
    track = placed.parts["track"]
    return max(0.0, min(1.0, (position[0] - track.x) / max(1, track.width)))


def draw_form(game, placed_rows: list[PlacedRow], selected: int) -> None:
    palette = game.palette
    metrics = game.layout
    display = game.display
    for index, placed in enumerate(placed_rows):
        rect = pg.Rect(placed.rect.x, placed.rect.y, placed.rect.width, placed.rect.height)
        chosen = index == selected
        pg.draw.rect(display, palette.panel_alt, rect, border_radius=RADIUS)
        pg.draw.rect(
            display,
            palette.selected if chosen else palette.border,
            rect,
            BORDER_SELECTED if chosen else BORDER_HAIRLINE,
            border_radius=RADIUS,
        )
        game.draw_text_left(
            placed.row.label,
            metrics.font_normal,
            rect.x + metrics.gap,
            rect.centery,
            palette.text if placed.row.enabled else palette.muted,
            placed.control.x - rect.x - metrics.gap * 2,
        )
        _DRAWERS[placed.row.kind](game, placed)


def _box(game, placed: PlacedRow) -> pg.Rect:
    c = placed.control
    box = pg.Rect(c.x, c.y, c.width, c.height)
    pg.draw.rect(game.display, game.palette.panel, box, border_radius=RADIUS_SM)
    pg.draw.rect(game.display, game.palette.border, box, BORDER_HAIRLINE, border_radius=RADIUS_SM)
    return box


def _draw_field(game, placed: PlacedRow) -> None:
    box = _box(game, placed)
    gap = game.layout.gap
    game.draw_text_left(
        placed.row.value, game.layout.font_normal, box.x + gap, box.centery,
        game.palette.text, box.width - gap * 2,
    )


def _draw_dropdown(game, placed: PlacedRow) -> None:
    box = _box(game, placed)
    gap = game.layout.gap
    game.draw_text_left(
        placed.row.value, game.layout.font_normal, box.x + gap, box.centery,
        game.palette.text, box.width - gap * 4,
    )
    game.draw_text("▼", game.layout.font_small, box.right - gap * 1.5, box.centery, game.palette.muted)


def _draw_toggle(game, placed: PlacedRow) -> None:
    palette, c = game.palette, placed.control
    height = c.height
    track = pg.Rect(c.right - int(height * 1.8), c.y, int(height * 1.8), height)
    on = placed.row.on
    pg.draw.rect(game.display, palette.success if on else palette.panel, track, border_radius=height // 2)
    pg.draw.rect(game.display, palette.border, track, BORDER_HAIRLINE, border_radius=height // 2)
    knob_x = track.right - height // 2 if on else track.x + height // 2
    pg.draw.circle(game.display, palette.text, (knob_x, track.centery), max(3, height // 2 - 3))
    game.draw_text_left(
        placed.row.value, game.layout.font_normal, c.x, c.center[1],
        palette.text if on else palette.muted, track.x - c.x - game.layout.gap,
    )


def _draw_choice(game, placed: PlacedRow) -> None:
    palette = game.palette
    _box(game, placed)
    for index, label in enumerate(placed.row.choices):
        part = placed.parts[f"choice:{index}"]
        segment = pg.Rect(part.x, part.y, part.width, part.height).inflate(-6, -6)
        active = index == placed.row.active
        if active:
            pg.draw.rect(game.display, palette.text, segment, border_radius=RADIUS_SM)
        game.draw_text(
            label, game.layout.font_normal, segment.centerx, segment.centery,
            palette.panel if active else palette.muted, max_width=segment.width - 6,
        )


def _draw_stepper(game, placed: PlacedRow) -> None:
    palette = game.palette
    box = _box(game, placed)
    side = box.height
    colour = palette.text if placed.row.enabled else palette.border
    for name, direction in (("prev", -1), ("next", 1)):
        if name not in placed.parts:
            continue
        part = placed.parts[name]
        cx, cy, r = part.center[0], part.center[1], max(4, side // 6)
        pg.draw.polygon(
            game.display, colour,
            [(cx + direction * r, cy), (cx - direction * r, cy - r), (cx - direction * r, cy + r)],
        )
    game.draw_text_left(
        placed.row.value, game.layout.font_normal, box.x + side, box.centery,
        palette.text if placed.row.enabled else palette.muted, box.width - side * 2,
    )


def _draw_slider(game, placed: PlacedRow) -> None:
    palette, c = game.palette, placed.control
    track_part = placed.parts["track"]
    track = pg.Rect(track_part.x, c.center[1] - 3, track_part.width, 6)
    fill = track.copy()
    fill.width = int(track.width * max(0.0, min(1.0, placed.row.fraction)))
    pg.draw.rect(game.display, palette.panel, track, border_radius=RADIUS_TRACK)
    pg.draw.rect(game.display, palette.border, track, BORDER_HAIRLINE, border_radius=RADIUS_TRACK)
    if fill.width:
        pg.draw.rect(game.display, palette.muted, fill, border_radius=RADIUS_TRACK)
    pg.draw.circle(game.display, palette.text, (track.x + fill.width, track.centery), max(5, c.height // 3))
    game.draw_text_left(
        placed.row.value, game.layout.font_normal, track_part.right + game.layout.gap * 1.5, c.center[1],
        palette.text, c.right - track_part.right - game.layout.gap * 1.5,
    )


_DRAWERS = {
    "toggle": _draw_toggle,
    "choice": _draw_choice,
    "slider": _draw_slider,
    "dropdown": _draw_dropdown,
    "field": _draw_field,
    "stepper": _draw_stepper,
}
