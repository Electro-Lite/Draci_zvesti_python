"""Responsive geometry for the counter-deck Training Arena."""

from __future__ import annotations

from dataclasses import dataclass

from py_game.ui.layout import LayoutMetrics, RectSpec


@dataclass(frozen=True)
class CounterDashboardLayout:
    mode: str
    viewport: RectSpec
    subject: RectSpec
    result: RectSpec
    candidates: RectSpec
    counter: RectSpec
    footer: RectSpec
    max_scroll: int


def counter_dashboard_layout(
    metrics: LayoutMetrics,
    *,
    measure,
    scroll: int = 0,
) -> CounterDashboardLayout:
    """Place the panels. ``measure(name, width)`` is the height panel ``name`` needs at ``width``."""
    header_bottom = metrics.margin + metrics.font_large + metrics.font_small + metrics.gap * 3
    footer = RectSpec(
        metrics.margin,
        metrics.height - metrics.margin - metrics.target_height,
        metrics.width - metrics.margin * 2,
        metrics.target_height,
    )
    viewport = RectSpec(
        metrics.margin,
        header_bottom,
        metrics.width - metrics.margin * 2,
        max(1, footer.y - metrics.gap - header_bottom),
    )
    # The candidate list scrolls inside its own panel, so it only needs room for a few rows.
    candidates_minimum = max(330, 13 * max(21, metrics.font_small + 5))
    mode = "wide" if metrics.width >= 1050 else "compact"
    if mode == "wide":
        left, center, right = metrics.columns(viewport, (0.28, 0.44, 0.28))
        subject_height = measure("subject", left.width)
        result_height = measure("result", center.width)
        counter_height = measure("counter", right.width)
        # One shared column height, at least the window, so the panels line up.
        column = max(
            subject_height,
            counter_height,
            result_height + metrics.gap + candidates_minimum,
            viewport.height,
        )
        max_scroll = max(0, column - viewport.height)
        offset = min(max(0, scroll), max_scroll)
        result = RectSpec(center.x, center.y - offset, center.width, result_height)
        candidates = RectSpec(
            center.x, result.bottom + metrics.gap, center.width, column - result_height - metrics.gap
        )
        return CounterDashboardLayout(
            mode,
            viewport,
            RectSpec(left.x, left.y - offset, left.width, column),
            result,
            candidates,
            RectSpec(right.x, right.y - offset, right.width, column),
            footer,
            max_scroll,
        )

    heights = (
        measure("subject", viewport.width),
        measure("result", viewport.width),
        candidates_minimum,
        measure("counter", viewport.width),
    )
    content_height = sum(heights) + metrics.gap * 3
    max_scroll = max(0, content_height - viewport.height)
    offset = min(max(0, scroll), max_scroll)
    y = viewport.y - offset
    panels = []
    for height in heights:
        panels.append(RectSpec(viewport.x, y, viewport.width, height))
        y += height + metrics.gap
    subject, result, candidates, counter = panels
    return CounterDashboardLayout(
        mode, viewport, subject, result, candidates, counter, footer, max_scroll
    )
