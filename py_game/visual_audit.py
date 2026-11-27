"""Render the visual_review screens and flag text that does not fit its box.

    python -m py_game.visual_audit --sizes 1280x720,1920x1080 --languages en,cs --json after.json
    python -m py_game.visual_audit --json after.json --compare before.json

For every screen it records each piece of text that is drawn, and reports text
that spills out of the smallest box around it, overlaps other text, runs off the
screen, was truncated with "..." or was shrunk a lot to fit a button.

This is a screening tool, not a verdict. Text under a dimmed dialog and content
clipped by a scroll viewport are reported too, and text lying on a graphic of
about its own height (a label on a bar) is not seen at all. Run it before and
after a layout change with ``--compare`` and look at the screenshots from
``python -m py_game.visual_review`` for whatever is new.
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import json
import sys
from pathlib import Path

import pygame as pg

from py_game import visual_review
from py_game.game import Game
from py_game.language import get_language

DEFAULT_SIZES = ((1280, 720), (1920, 1080), (1024, 768), (800, 600))
DEFAULT_LANGUAGES = ("en", "cs")
SHRINK_LIMIT = 0.85  # a button label scaled below this much of its size is reported
OCCLUDER_SHARE = 0.2  # a filled box this large (of the screen) hides text drawn before it


class _Recording:
    """What one screen drew: text with where it landed, boxes, and shrunk labels."""

    def __init__(self):
        self.target = None
        self.rendered = {}  # id(text surface) -> (surface, text)
        self.texts = []
        self.rects = []
        self.shrinks = []
        self.filled = []  # (texts drawn so far, boxes drawn so far, rect) of every filled box

    def clear(self, target):
        self.target = target
        self.rendered.clear()
        self.texts.clear()
        self.rects.clear()
        self.shrinks.clear()
        self.filled.clear()


@contextlib.contextmanager
def _instrumented(recording: _Recording):
    """Record text, boxes and shrunk labels while the block runs, then put pygame back."""
    original = (pg.font.Font, pg.Surface, pg.draw.rect, pg.transform.smoothscale)

    class RecordingFont(pg.font.Font):
        def render(self, text, antialias, color, *background):
            surface = super().render(text, antialias, color, *background)
            recording.rendered[id(surface)] = (surface, str(text))
            return surface

    class RecordingSurface(pg.Surface):
        def blit(self, source, dest, *args, **kwargs):
            result = super().blit(source, dest, *args, **kwargs)
            if self is recording.target:
                entry = recording.rendered.get(id(source))
                if entry is not None and entry[0] is source:
                    recording.texts.append((entry[1], pg.Rect(result)))
            return result

    def draw_rect(surface, color, rect, *args, **kwargs):
        if surface is recording.target:
            with contextlib.suppress(TypeError, ValueError):
                box = pg.Rect(rect)
                if (args[0] if args else kwargs.get("width", 0)) == 0:
                    recording.filled.append((len(recording.texts), len(recording.rects), box))
                recording.rects.append(box)
        return original[2](surface, color, rect, *args, **kwargs)

    def smoothscale(surface, size, *args, **kwargs):
        # Only Button.draw shrinks labels this way.
        if sys._getframe(1).f_code.co_filename.endswith("widgets.py"):
            entry = recording.rendered.get(id(surface))
            recording.shrinks.append((entry[1] if entry else "?", round(size[0] / max(1, surface.get_width()), 2)))
        return original[3](surface, size, *args, **kwargs)

    pg.font.Font, pg.Surface, pg.draw.rect, pg.transform.smoothscale = RecordingFont, RecordingSurface, draw_rect, smoothscale
    try:
        yield
    finally:
        pg.font.Font, pg.Surface, pg.draw.rect, pg.transform.smoothscale = original


def find_issues(size, texts, rects, shrinks, filled=()):
    """Return (kind, text, a, b) for every layout problem in one rendered frame.

    ``filled`` lists (texts drawn before it, boxes drawn before it, rect) for
    filled boxes. A large one (a dialog over its page) hides whatever was drawn
    before it, wherever it covers it, so that is not reported.
    """
    screen = pg.Rect(0, 0, *size)
    covers = [
        (text_count, box_count, box)
        for text_count, box_count, box in filled
        if box.width * box.height >= OCCLUDER_SHARE * screen.width * screen.height
    ]

    def hidden_text(position, point):
        return any(position < text_count and box.collidepoint(point) for text_count, _, box in covers)

    def hidden_box(position, box, text_position, point):
        # Hidden at ``point`` when a panel drawn after the box and before the text covers it.
        return any(
            position < box_count and text_position >= text_count and cover.collidepoint(point)
            for text_count, box_count, cover in covers
        )

    shown = [(position, text, rect) for position, (text, rect) in enumerate(texts) if not hidden_text(position, rect.center)]
    issues = []
    for _, text, rect in shown:
        if rect.width > 2 and not screen.inflate(2, 2).contains(rect):
            issues.append(("offscreen", text, tuple(rect), None))
        if text.endswith(("…", "...")) and len(text) > 4:
            issues.append(("truncated", text, tuple(rect), None))
    boxes = [(position, r) for position, r in enumerate(rects) if r.width >= 24 and r.height >= 16]
    for position, text, rect in shown:
        if rect.width < 4 or not text.strip():
            continue
        around = [box for box_position, box in boxes if box.collidepoint(rect.center) and not hidden_box(box_position, box, position, rect.center)]
        if not around:
            continue
        box = min(around, key=lambda r: r.width * r.height)
        tolerance = max(3, int(rect.height * 0.25))
        if not box.inflate(6, tolerance * 2).contains(rect):
            issues.append(("spill", text, tuple(rect), tuple(box)))
    for index, (first_position, first_text, first) in enumerate(shown):
        for _, second_text, second in shown[index + 1:]:
            if first_text == second_text:
                continue
            overlap = first.clip(second)
            if (
                overlap.width > 0
                and overlap.height > 0.35 * min(first.height, second.height)
                and overlap.width > 0.2 * min(first.width, second.width)
                and not any(first_position < text_count and cover.contains(overlap) for text_count, _, cover in covers)
            ):
                issues.append(("overlap", f"{first_text} || {second_text}", tuple(first), tuple(second)))
    for text, factor in shrinks:
        if factor < SHRINK_LIMIT:
            issues.append(("shrunk", text, factor, None))
    return issues


def run_audit(sizes=DEFAULT_SIZES, languages=DEFAULT_LANGUAGES, screens=None, save_dir: Path | None = None):
    """Render each screen at each size and language; return (issues, errors).

    ``screens`` limits the run to renderers with those names (default: all).
    """
    renderers = [r for r in visual_review.RENDERERS if screens is None or r.__name__ in screens]
    if save_dir is not None:
        save_dir.mkdir(parents=True, exist_ok=True)
    recording = _Recording()
    issues, errors = [], []
    with _instrumented(recording):
        game = Game()  # created inside, so its display surface is recorded
        try:
            for language in languages:
                game.settings.language = language
                game.language = get_language(language)
                game.assets.set_language(language)
                for size in sizes:
                    game.settings.fullscreen = False
                    game.resize(*size)
                    for renderer in renderers:
                        recording.clear(game.display)
                        visual_review.reset_state(game)
                        try:
                            renderer(game, save_dir, size)
                        except Exception as error:  # noqa: BLE001 - report the screen, keep auditing
                            errors.append({"language": language, "size": size, "screen": renderer.__name__, "error": repr(error)[:200]})
                            continue
                        for kind, text, a, b in find_issues(size, recording.texts, recording.rects, recording.shrinks, recording.filled):
                            issues.append(
                                {"language": language, "size": list(size), "screen": renderer.__name__, "kind": kind, "text": text[:90], "a": a, "b": b}
                            )
        finally:
            pg.quit()
    return issues, errors


def _key(issue):
    return (issue["language"], tuple(issue["size"]), issue["screen"], issue["kind"], issue["text"])


def new_issues(issues, baseline):
    """Issues that the baseline run did not have."""
    known = {_key(issue) for issue in baseline}
    return [issue for issue in issues if _key(issue) not in known]


def _parse_sizes(text):
    return tuple(tuple(int(part) for part in item.split("x")) for item in text.split(","))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--sizes", type=_parse_sizes, default=DEFAULT_SIZES, help="WxH,WxH,...")
    parser.add_argument("--languages", default=",".join(DEFAULT_LANGUAGES))
    parser.add_argument("--json", type=Path, help="write all issues here")
    parser.add_argument("--compare", type=Path, help="a --json file from an earlier run; list only what is new")
    parser.add_argument("--save-dir", type=Path, help="also save the screenshots")
    args = parser.parse_args()

    issues, errors = run_audit(args.sizes, tuple(args.languages.split(",")), save_dir=args.save_dir)
    if args.json:
        args.json.write_text(json.dumps({"issues": issues, "errors": errors}))
    shown = issues
    if args.compare:
        shown = new_issues(issues, json.loads(args.compare.read_text())["issues"])
    counts = collections.Counter(issue["kind"] for issue in shown)
    print(f"{len(shown)} {'new ' if args.compare else ''}issues {dict(counts)}; {len(errors)} screens failed to render")
    for error in errors:
        print("  FAILED", error["screen"], error["size"], error["error"])
    for issue in sorted(shown, key=lambda i: (i["screen"], i["kind"], i["text"])):
        print(f"  {issue['screen']:34s} {issue['kind']:9s} {issue['language']} {'x'.join(map(str, issue['size'])):>9s}  {issue['text']}")


if __name__ == "__main__":
    main()
