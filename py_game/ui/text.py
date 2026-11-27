"""Text helpers shared by screens that show paragraphs."""

from __future__ import annotations


def wrap_text(font, text: str, max_width: int) -> list[str]:
    """Break ``text`` into lines no wider than ``max_width`` (a single long word stays whole)."""
    lines: list[str] = []
    current = ""
    for word in str(text).split():
        candidate = f"{current} {word}".strip()
        if current and font.size(candidate)[0] > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines
