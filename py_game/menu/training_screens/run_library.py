"""The run library, its filter dialog and run details."""

from __future__ import annotations

import pygame as pg

from py_game.training_service import TrainingJob
from py_game.ui.layout import RectSpec
from py_game.ui.stack import Stack
from py_game.ui.training_runs import (
    GENERATION_FILTERS,
    MISSION_FILTERS,
    ORIGIN_FILTERS,
    SORT_FIELDS,
    STARTED_FILTERS,
    STATUS_FILTERS,
    RunFilters,
    combined_runs,
    paginate_runs,
    query_runs,
    run_id,
    run_status,
    run_title,
)
from py_game.ui.widgets import Button
from py_game.training_lifecycle import PARTIAL_RESULT_STATUSES
from py_game.theme import BORDER, RADIUS, RADIUS_LG


class RunLibraryScreen:
    """Methods for the run library, its filter dialog and run details."""

    def _run_rows(self):
        return [
            (f"{run_id(item)}  {run_title(item)}  [{run_status(item)}]", item)
            for item in combined_runs(
                self.service,
                self.jobs,
                self.database_runs,
                self._linked_database_run_ids,
            )
        ]

    def _run_filters(self):
        return RunFilters(
            status=STATUS_FILTERS[self.run_filter_status_index],
            mission=MISSION_FILTERS[self.run_filter_mission_index],
            origin=ORIGIN_FILTERS[self.run_filter_origin_index],
            started=STARTED_FILTERS[self.run_filter_started_index],
            generations=GENERATION_FILTERS[self.run_filter_generations_index],
        )

    def _queried_runs(self):
        return query_runs(
            combined_runs(
                self.service,
                self.jobs,
                self.database_runs,
                self._linked_database_run_ids,
            ),
            search=self.run_search.value,
            sort_field=SORT_FIELDS[self.run_sort_index],
            descending=self.run_sort_descending,
            filters=self._run_filters(),
        )

    def _run_library_layout(self):
        metrics = self.game.layout
        width = min(
            self.game.DISPLAY_W - metrics.margin * 2,
            round(1080 * max(1.0, metrics.scale)),
        )
        x = (self.game.DISPLAY_W - width) // 2
        top = metrics.margin + metrics.font_large + metrics.font_small + metrics.gap * 3
        control_height = metrics.target_height
        back = RectSpec(x, top, width, control_height)
        search = RectSpec(x, back.bottom + metrics.gap, width, control_height)
        toolbar = RectSpec(x, search.bottom + metrics.gap, width, control_height)
        list_top = toolbar.bottom + metrics.gap
        listing = RectSpec(
            x,
            list_top,
            width,
            max(1, self.game.DISPLAY_H - metrics.margin - list_top),
        )
        return {"back": back, "search": search, "toolbar": toolbar, "list": listing}

    @staticmethod
    def _run_library_label(item):
        # UI job IDs already contain the run label, so showing both repeats the
        # same long text and forces it to an unreadably small size. Database
        # runs retain their compact "DB N" identity because it is not part of
        # their title.
        identity = "" if isinstance(item, TrainingJob) else f"{run_id(item)}  "
        return f"{identity}{run_title(item)}  [{run_status(item)}]"

    def _localized_run_library_label(self, item):
        identity = "" if isinstance(item, TrainingJob) else f"{run_id(item)}  "
        return f"{identity}{run_title(item)}  [{self._status_display_label(run_status(item))}]"

    def _prepare_run_view(self):
        layout = self._run_library_layout()
        queried = self._queried_runs()
        page_items, self.run_page, page_count = paginate_runs(
            queried,
            self.run_page,
            10,
        )
        self.run_page_items = page_items
        self.run_selected = max(
            0,
            min(self.run_selected, max(0, len(page_items) - 1)),
        )
        mouse = self.game.mouse_position
        metrics = self.game.layout
        self.run_search_rect = layout["search"]
        actions = metrics.columns(layout["back"], (0.28, 0.34, 0.38))
        toolbar = layout["toolbar"]
        columns = metrics.columns(toolbar, (0.19, 0.16, 0.15, 0.17, 0.33))
        pager = metrics.columns(columns[4], (0.20, 0.60, 0.20), gap=max(2, metrics.gap // 2))
        filters = self._run_filters()
        selected_item = page_items[self.run_selected] if page_items else None
        selected_status = str(getattr(selected_item, "status", "") or "").lower()
        can_delete = (
            selected_item is not None
            and selected_status not in {"pending", "running", "pausing", "stopping"}
            and not (
                self._delete_thread is not None
                and self._delete_thread.is_alive()
            )
        )
        control_specs = (
            ("back", self.tr("back"), actions[0], True),
            ("details", self.tr("training_view_details"), actions[1], selected_item is not None),
            ("open", self.tr("training_open_run"), actions[2], selected_item is not None),
            (
                "sort",
                self.tr("training_sort_date") if SORT_FIELDS[self.run_sort_index] == "Date" else self.tr("training_sort_by", field=self.translate(SORT_FIELDS[self.run_sort_index])),
                columns[0],
                True,
            ),
            (
                "order",
                self.tr("training_order_desc") if self.run_sort_descending else self.tr("training_order_asc"),
                columns[1],
                True,
            ),
            (
                "filter",
                f"{self.tr('training_filter')} ({filters.active_count})" if filters.active_count else self.tr("training_filter"),
                columns[2],
                True,
            ),
            (
                "delete",
                self.tr("decks_delete") if self.game.DISPLAY_W < 900 else self.tr("training_delete_selected"),
                columns[3],
                can_delete,
            ),
            ("previous_page", "<", pager[0], self.run_page > 0),
            ("page", self.tr("training_page", current=self.run_page + 1, total=page_count), pager[1], False),
            ("next_page", ">", pager[2], self.run_page + 1 < page_count),
        )
        self.run_buttons = [
            Button(
                key,
                label,
                rect,
                enabled=enabled,
                hovered=rect.contains(mouse),
                destructive=key == "delete",
            )
            for key, label, rect, enabled in control_specs
        ]
        row_gap = max(3, metrics.gap // 3)
        rows = metrics.vertical_rows(
            10,
            layout["list"],
            gap=row_gap,
        )
        for index, (item, rect) in enumerate(zip(page_items, rows)):
            self.run_buttons.append(
                Button(
                    f"run:{index}",
                    self._localized_run_library_label(item),
                    rect,
                    selected=index == self.run_selected,
                    hovered=rect.contains(mouse),
                )
            )
        self._prepare_filter_buttons()
        return layout, queried, page_count

    def _prepare_filter_buttons(self):
        metrics = self.game.layout
        panel = metrics.centered_panel(0.72, 0.82, max_width=820)
        header = self.game.text_height(metrics.font_large, True) + self.game.text_height(metrics.font_small)
        top = panel.y + metrics.margin + header + metrics.gap
        area = RectSpec(
            panel.x + metrics.margin,
            top,
            panel.width - metrics.margin * 2,
            panel.bottom - metrics.margin - top,
        )
        rows = metrics.vertical_rows(8, area, gap=max(4, metrics.gap // 2))
        labels = (
            ("filter_status", self.tr("filter_row_status", value=self.translate(STATUS_FILTERS[self.run_filter_pending_status]))),
            ("filter_mission", self.tr("filter_row_mission", value=self.translate(MISSION_FILTERS[self.run_filter_pending_mission]))),
            ("filter_origin", self.tr("filter_row_origin", value=self.translate(ORIGIN_FILTERS[self.run_filter_pending_origin]))),
            ("filter_started", self.tr("filter_row_started", value=self.translate(STARTED_FILTERS[self.run_filter_pending_started]))),
            (
                "filter_generations",
                self.tr("filter_row_generations", value=self.translate(GENERATION_FILTERS[self.run_filter_pending_generations])),
            ),
            ("filter_clear", self.tr("filter_clear")),
            ("filter_cancel", self.tr("cancel")),
            ("filter_apply", self.tr("filter_apply")),
        )
        self.run_filter_buttons = [
            Button(
                key,
                label,
                rect,
                selected=index == self.run_filter_selected,
                hovered=rect.contains(self.game.mouse_position),
            )
            for index, ((key, label), rect) in enumerate(zip(labels, rows))
        ]
        return panel

    def _activate_run(self, value, *, watched_live=False):
        if value == "back" or value == "setup":
            self.view = "setup"
            self.selected = 1
        else:
            self.dashboard_item = value
            self.dashboard_action = 0
            self.dashboard_page = 0
            self.dashboard_telemetry = None
            self.dashboard_insights = None
            self.dashboard_scroll = 0
            self.dashboard_max_scroll = 0
            self.dashboard_watching_live = bool(watched_live)
            self.dashboard_results_opened = False
            self.dashboard_artifact_status = None
            self.counter_candidate_key = None
            self.counter_candidate_scroll = 0
            self.counter_candidate_keys = ()
            self.counter_candidate_rects = []
            self.counter_candidate_viewport = None
            self.counter_candidate_capacity = 1
            self.counter_focus = "candidates"
            self.evolution_selected_deck_id = None
            self.evolution_generation_filter = None
            self.evolution_deck_scroll = 0
            self.evolution_deck_keys = ()
            self.evolution_deck_rects = []
            self.evolution_deck_viewport = None
            self.evolution_focus = "decks"
            self._close_adoption()
            self._dashboard_last_refresh = -1000
            self.view = "dashboard"
            if str(getattr(value, "status", "")).lower() in {
                "completed",
                *PARTIAL_RESULT_STATUSES,
            }:
                self._start_insight_refresh(value)

    def _open_run_filter(self):
        self.run_filter_pending_status = self.run_filter_status_index
        self.run_filter_pending_mission = self.run_filter_mission_index
        self.run_filter_pending_origin = self.run_filter_origin_index
        self.run_filter_pending_started = self.run_filter_started_index
        self.run_filter_pending_generations = self.run_filter_generations_index
        self.run_filter_selected = 0
        self.run_filter_open = True

    def _cycle_pending_run_filter(self, key, direction):
        options = {
            "filter_status": ("run_filter_pending_status", STATUS_FILTERS),
            "filter_mission": ("run_filter_pending_mission", MISSION_FILTERS),
            "filter_origin": ("run_filter_pending_origin", ORIGIN_FILTERS),
            "filter_started": ("run_filter_pending_started", STARTED_FILTERS),
            "filter_generations": (
                "run_filter_pending_generations",
                GENERATION_FILTERS,
            ),
        }
        if key not in options:
            return
        attribute, values = options[key]
        setattr(
            self,
            attribute,
            self._cycle(getattr(self, attribute), len(values), direction),
        )

    def _apply_run_filter_action(self, key):
        if key.startswith("filter_") and key not in {
            "filter_clear",
            "filter_cancel",
            "filter_apply",
        }:
            self._cycle_pending_run_filter(key, 1)
        elif key == "filter_clear":
            self.run_filter_pending_status = 0
            self.run_filter_pending_mission = 0
            self.run_filter_pending_origin = 0
            self.run_filter_pending_started = 0
            self.run_filter_pending_generations = 0
        elif key == "filter_cancel":
            self.run_filter_open = False
        elif key == "filter_apply":
            self.run_filter_status_index = self.run_filter_pending_status
            self.run_filter_mission_index = self.run_filter_pending_mission
            self.run_filter_origin_index = self.run_filter_pending_origin
            self.run_filter_started_index = self.run_filter_pending_started
            self.run_filter_generations_index = self.run_filter_pending_generations
            self.run_page = 0
            self.run_selected = 0
            self.run_filter_open = False

    def _check_run_filter_input(self):
        if self.game.BACK_KEY:
            self.run_filter_open = False
            return
        if self.game.UP_KEY:
            self.run_filter_selected = (
                self.run_filter_selected - 1
            ) % len(self.run_filter_buttons)
        elif self.game.DOWN_KEY:
            self.run_filter_selected = (
                self.run_filter_selected + 1
            ) % len(self.run_filter_buttons)
        if self.game.LEFT_KEY or self.game.RIGHT_KEY:
            direction = -1 if self.game.LEFT_KEY else 1
            self._cycle_pending_run_filter(
                self.run_filter_buttons[self.run_filter_selected].key,
                direction,
            )
        if self.game.mouse_clicked:
            for index, button in enumerate(self.run_filter_buttons):
                if button.hit_test(self.game.mouse_position):
                    self.run_filter_selected = index
                    self._apply_run_filter_action(button.key)
                    return
        if self.game.START_KEY:
            self._apply_run_filter_action(
                self.run_filter_buttons[self.run_filter_selected].key
            )

    def _activate_run_library_button(self, key):
        if key == "back":
            self.view = "setup"
            self.selected = 1
        elif key == "sort":
            self.run_sort_index = self._cycle(
                self.run_sort_index,
                len(SORT_FIELDS),
                1,
            )
            self.run_page = 0
            self.run_selected = 0
        elif key == "order":
            self.run_sort_descending = not self.run_sort_descending
            self.run_page = 0
            self.run_selected = 0
        elif key == "filter":
            self._open_run_filter()
        elif key == "delete":
            self._delete_selected_run()
        elif key == "details":
            self._show_selected_run_details()
        elif key == "open":
            self._open_selected_run()
        elif key == "previous_page":
            self.run_page = max(0, self.run_page - 1)
            self.run_selected = 0
        elif key == "next_page":
            self.run_page += 1
            self.run_selected = 0
        elif key.startswith("run:"):
            index = int(key.split(":", 1)[1])
            if 0 <= index < len(self.run_page_items):
                self.run_selected = index

    def _selected_library_run(self):
        if not self.run_page_items:
            return None
        return self.run_page_items[
            min(self.run_selected, len(self.run_page_items) - 1)
        ]

    def _open_selected_run(self):
        item = self._selected_library_run()
        if item is not None:
            self._activate_run(item)

    def _show_selected_run_details(self):
        item = self._selected_library_run()
        if item is not None:
            self._detail_dialog(item)

    def _check_runs_input(self):
        self._prepare_run_view()
        if self.run_filter_open:
            self._check_run_filter_input()
            return

        previous_search = self.run_search.value
        if self.run_search.focused:
            for event in self.game.events:
                if event.type != pg.KEYDOWN:
                    continue
                if event.key == pg.K_ESCAPE:
                    self.run_search.focused = False
                    self.game.BACK_KEY = False
                elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                    self.run_search.focused = False
                    self.game.START_KEY = False
                else:
                    self.run_search.handle_event(event)
                    if event.key == pg.K_BACKSPACE:
                        self.game.BACK_KEY = False
                    if event.key == pg.K_SPACE:
                        self.game.START_KEY = False
            if self.run_search.value != previous_search:
                self.run_page = 0
                self.run_selected = 0

        if self.game.mouse_clicked:
            if self.run_search_rect.contains(self.game.mouse_position):
                self.run_search.focused = True
                return
            self.run_search.focused = False
            for button in self.run_buttons:
                if button.hit_test(self.game.mouse_position):
                    if button.key.startswith("run:"):
                        index = int(button.key.split(":", 1)[1])
                        if 0 <= index < len(self.run_page_items):
                            self.run_selected = index
                            if self._is_double_click(button.key):
                                self._open_selected_run()
                        return
                    self._activate_run_library_button(button.key)
                    return

        if self.run_search.focused:
            return
        if self.game.BACK_KEY:
            self.view = "setup"
            self.selected = 1
            return
        if self.game.mouse_wheel:
            self.run_page = max(0, self.run_page - self.game.mouse_wheel)
            self.run_selected = 0
        if self.game.LEFT_KEY:
            self._activate_run_library_button("previous_page")
        elif self.game.RIGHT_KEY:
            self._activate_run_library_button("next_page")
        if self.run_page_items:
            if self.game.UP_KEY:
                self.run_selected = (self.run_selected - 1) % len(self.run_page_items)
            elif self.game.DOWN_KEY:
                self.run_selected = (self.run_selected + 1) % len(self.run_page_items)
            if self.game.START_KEY:
                self._open_selected_run()
            if any(
                event.type == pg.KEYDOWN and event.key == pg.K_d
                for event in self.game.events
            ):
                self._show_selected_run_details()
            if any(
                event.type == pg.KEYDOWN and event.key == pg.K_DELETE
                for event in self.game.events
            ):
                self._delete_selected_run()

    def _draw_run_filter_dialog(self):
        shade = pg.Surface((self.game.DISPLAY_W, self.game.DISPLAY_H), pg.SRCALPHA)
        shade.fill((0, 0, 0, 165))
        self.game.display.blit(shade, (0, 0))
        panel = self._prepare_filter_buttons()
        rect = pg.Rect(panel.x, panel.y, panel.width, panel.height)
        pg.draw.rect(self.game.display, self.game.palette.panel, rect, border_radius=RADIUS_LG)
        pg.draw.rect(
            self.game.display,
            self.game.palette.accent,
            rect,
            BORDER,
            border_radius=RADIUS_LG,
        )
        metrics = self.game.layout
        stack = Stack(self.game, panel.x + metrics.margin, panel.y + metrics.margin, panel.width - metrics.margin * 2)
        stack.line(self.tr("filter_title"), metrics.font_large, self.game.palette.text, heading=True, center=True)
        stack.line(self.tr("filter_hint"), metrics.font_small, self.game.palette.muted, center=True)
        self.draw_buttons(self.run_filter_buttons)

    def draw_training_runs(self):
        layout, queried, _page_count = self._prepare_run_view()
        self.draw_background()
        self.draw_title(
            self.tr("training_runs_title"),
            self.tr("training_runs_subtitle", count=len(queried)),
        )
        for button in self.run_buttons:
            size = self.game.layout.font_normal
            if button.key.startswith("run:"):
                size = self._fitted_text_size(
                    button.label,
                    size,
                    max(1, button.rect.width - self.game.layout.gap * 2),
                    minimum=6,
                )
            button.draw(
                self.game.display,
                pg.font.Font(self.game.font_name, size),
                self.game.palette,
            )

        search = pg.Rect(
            layout["search"].x,
            layout["search"].y,
            layout["search"].width,
            layout["search"].height,
        )
        pg.draw.rect(
            self.game.display,
            self.game.palette.panel_alt,
            search,
            border_radius=RADIUS,
        )
        pg.draw.rect(
            self.game.display,
            self.game.palette.accent
            if self.run_search.focused
            else self.game.palette.border,
            search,
            BORDER,
            border_radius=RADIUS,
        )
        search_text = self.run_search.value
        self.game.draw_text_left(
            search_text or self.tr("training_search_name"),
            self.game.layout.font_normal,
            search.x + self.game.layout.gap,
            search.centery,
            self.game.palette.text if search_text else self.game.palette.muted,
            search.width - self.game.layout.gap * 2,
        )
        if not self.run_page_items:
            self.game.draw_text(
                self.tr("training_no_runs"),
                self.game.layout.font_normal,
                layout["list"].center[0],
                layout["list"].center[1],
                self.game.palette.muted,
            )
        if self.run_filter_open:
            self._draw_run_filter_dialog()
