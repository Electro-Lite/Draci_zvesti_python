"""Responsive geometry for the fixed-deck matchup Training Arena."""

from __future__ import annotations

from dataclasses import dataclass

from py_game.ui.layout import LayoutMetrics, RectSpec


@dataclass(frozen=True)
class MatchupDashboardLayout:
    mode: str
    viewport: RectSpec
    decks: RectSpec
    checkpoints: RectSpec
    reading: RectSpec
    footer: RectSpec
    max_scroll: int


def matchup_dashboard_layout(
    metrics: LayoutMetrics,
    *,
    measure,
    scroll: int = 0,
) -> MatchupDashboardLayout:
    """Return wide columns or compact stacked sections with one scroll axis.

    ``measure(name, width)`` is the height panel ``name`` needs at ``width``.
    """
    header_bottom = metrics.margin + metrics.font_large + metrics.font_small + metrics.gap * 3
    footer_height = metrics.target_height
    viewport = RectSpec(
        metrics.margin,
        header_bottom,
        metrics.width - metrics.margin * 2,
        max(1, metrics.height - header_bottom - footer_height - metrics.margin - metrics.gap),
    )
    footer = RectSpec(
        metrics.margin,
        metrics.height - metrics.margin - footer_height,
        metrics.width - metrics.margin * 2,
        footer_height,
    )
    mode = "wide" if metrics.width >= 1050 else "compact"
    if mode == "wide":
        left, center, right = metrics.columns(viewport, (0.27, 0.46, 0.27))
        # One shared column height, at least the window, so the panels line up.
        column = max(
            measure("decks", left.width),
            measure("checkpoints", center.width),
            measure("reading", right.width),
            viewport.height,
        )
        max_scroll = max(0, column - viewport.height)
        offset = min(max(0, scroll), max_scroll)
        return MatchupDashboardLayout(
            mode,
            viewport,
            RectSpec(left.x, left.y - offset, left.width, column),
            RectSpec(center.x, center.y - offset, center.width, column),
            RectSpec(right.x, right.y - offset, right.width, column),
            footer,
            max_scroll,
        )

    heights = [measure(name, viewport.width) for name in ("decks", "checkpoints", "reading")]
    content_height = sum(heights) + metrics.gap * 2
    max_scroll = max(0, content_height - viewport.height)
    offset = min(max(0, scroll), max_scroll)
    y = viewport.y - offset
    panels = []
    for height in heights:
        panels.append(RectSpec(viewport.x, y, viewport.width, height))
        y += height + metrics.gap
    decks, checkpoints, reading = panels
    return MatchupDashboardLayout(
        mode, viewport, decks, checkpoints, reading, footer, max_scroll
    )
