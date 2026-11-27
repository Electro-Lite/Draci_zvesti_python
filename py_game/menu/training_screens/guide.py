"""The training guide pages."""

from __future__ import annotations

import pygame as pg

from py_game.ui.layout import RectSpec
from py_game.ui.widgets import Button
from py_game.theme import BORDER_HAIRLINE, RADIUS


class GuideScreen:
    """Methods for the training guide pages."""

    def _check_about_input(self):
        pages = self._about_pages()
        if self.game.BACK_KEY:
            self.view = "setup"
            self.selected = 2
            return
        if self.game.LEFT_KEY:
            self.about_page = max(0, self.about_page - 1)
        elif self.game.RIGHT_KEY:
            self.about_page = min(len(pages) - 1, self.about_page + 1)
        if self.game.mouse_clicked:
            for button in self.about_buttons:
                if not button.hit_test(self.game.mouse_position):
                    continue
                if button.key == "back":
                    self.view = "setup"
                    self.selected = 2
                elif button.key == "previous":
                    self.about_page = max(0, self.about_page - 1)
                else:
                    if self.about_page == len(pages) - 1:
                        self.view = "setup"
                        self.selected = 2
                    else:
                        self.about_page += 1
                return
        if self.game.START_KEY:
            if self.about_page == len(pages) - 1:
                self.view = "setup"
                self.selected = 2
            else:
                self.about_page += 1

    def _about_pages(self):
        pages = list(self.ABOUT_PAGES)
        pages[0] = self.game.language.training_about_counter_v1
        return tuple(pages)

    def draw_training_about(self):
        self.draw_background()
        pages = self._about_pages()
        page_title, subtitle, entries = pages[self.about_page]
        self.draw_title(self.tr("training_about_title"), f"{page_title} · {self.about_page + 1}/{len(pages)}")
        metrics = self.game.layout
        panel_top = metrics.margin + metrics.font_large + metrics.font_small + metrics.gap * 3
        footer_y = self.game.DISPLAY_H - metrics.margin - metrics.target_height
        panel = RectSpec(
            metrics.margin,
            panel_top,
            self.game.DISPLAY_W - metrics.margin * 2,
            max(1, footer_y - metrics.gap - panel_top),
        )
        panel_rect = self._draw_dashboard_panel(panel, accent=self.game.palette.accent)
        self.game.draw_text_left(
            subtitle,
            metrics.font_small,
            panel_rect.x + metrics.margin,
            panel_rect.y + metrics.margin,
            self.game.palette.accent,
            panel_rect.width - metrics.margin * 2,
        )
        entry_area = RectSpec(
            panel.x + metrics.margin,
            panel.y + metrics.margin + metrics.font_small + metrics.gap,
            panel.width - metrics.margin * 2,
            panel.height - metrics.margin * 2 - metrics.font_small - metrics.gap,
        )
        rows = metrics.vertical_rows(
            len(entries),
            entry_area,
            gap=max(4, metrics.gap // 2),
        )
        for (heading, description), row in zip(entries, rows):
            rect = pg.Rect(row.x, row.y, row.width, row.height)
            pg.draw.rect(self.game.display, self.game.palette.panel_alt, rect, border_radius=RADIUS)
            pg.draw.rect(self.game.display, self.game.palette.border, rect, BORDER_HAIRLINE, border_radius=RADIUS)
            heading_width = min(max(150, row.width // 4), 280)
            self.game.draw_text_left(
                heading,
                metrics.font_small,
                row.x + metrics.gap,
                row.y + row.height // 2,
                self.game.palette.accent,
                heading_width - metrics.gap,
            )
            self.game.draw_text_left(
                description,
                max(11, metrics.font_small - 1),
                row.x + heading_width,
                row.y + row.height // 2,
                self.game.palette.text,
                row.width - heading_width - metrics.gap,
            )

        footer = RectSpec(
            metrics.margin,
            footer_y,
            self.game.DISPLAY_W - metrics.margin * 2,
            metrics.target_height,
        )
        gap = metrics.gap
        button_width = (footer.width - gap * 2) // 3
        labels = (
            ("back", self.tr("back")),
            ("previous", self.tr("training_previous")),
            (
                "next",
                self.tr("confirm") if self.about_page == len(pages) - 1 else self.tr("training_next"),
            ),
        )
        self.about_buttons = []
        for index, (key, label) in enumerate(labels):
            rect = RectSpec(
                footer.x + index * (button_width + gap),
                footer.y,
                button_width,
                footer.height,
            )
            self.about_buttons.append(
                Button(
                    key,
                    label,
                    rect,
                    enabled=key != "previous" or self.about_page > 0,
                    selected=key == "next",
                    hovered=rect.contains(self.game.mouse_position),
                )
            )
        self.draw_buttons(self.about_buttons)
