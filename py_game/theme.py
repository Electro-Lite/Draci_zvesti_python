from dataclasses import dataclass
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parent / "fonts"
BODY_FONT_FILE = "SourceSans3-Medium.otf"
HEADING_FONT_FILE = "EBGaramond-SemiBold.ttf"


def bundled_font(filename: str) -> str | None:
    """Return the path of a bundled font, or None so callers can fall back."""
    path = FONT_DIR / filename
    return str(path) if path.is_file() else None


MANA_COLORS: dict[str, tuple[int, int, int]] = {
    "RED": (211, 72, 75),
    "BLACK": (45, 49, 58),
    "BLUE": (68, 132, 207),
    "GREEN": (70, 154, 92),
}


# --- Shape and surface constants: every screen draws from these -------------
# Corner radii: small chips and list rows / buttons and fields / panels and dialogs.
RADIUS_SM = 6
RADIUS = 8
RADIUS_LG = 12
# Thin bars: scrollbar thumbs, slider tracks, progress segments.
RADIUS_TRACK = 3
# Border widths: hairline panels and rows / buttons, fields, dialogs / the selected item.
BORDER_HAIRLINE = 1
BORDER = 2
BORDER_SELECTED = 3
# Headings use a serif with a small x-height, so they are drawn slightly larger.
HEADING_SIZE_SCALE = 1.12
# Menu background: ornament opacity, and how strongly the active mana tints the base colour.
BACKGROUND_OVERLAY_OPACITY = 255
BACKGROUND_MANA_BASE_STRENGTH = 0.18


@dataclass(frozen=True)
class Palette:
    # Gruvbox dark: bg0_h/bg0/bg1/bg2/bg3 surfaces, fg text, yellow accent. Red/blue/black
    # belong to mana; green and red also mean win and loss.
    background: tuple[int, int, int] = (19, 22, 23)
    panel: tuple[int, int, int] = (40, 40, 40)
    panel_alt: tuple[int, int, int] = (60, 56, 54)
    hover: tuple[int, int, int] = (80, 73, 69)
    # Border colour of the selected/focused item (selection never changes the fill).
    selected: tuple[int, int, int] = (161, 115, 25)
    border: tuple[int, int, int] = (102, 92, 84)
    text: tuple[int, int, int] = (235, 219, 178)
    muted: tuple[int, int, int] = (168, 153, 132)
    accent: tuple[int, int, int] = (215, 153, 33)
    success: tuple[int, int, int] = (142, 192, 124)
    danger: tuple[int, int, int] = (251, 73, 52)
    disabled: tuple[int, int, int] = (50, 48, 47)
    board_slot: tuple[int, int, int] = (50, 48, 47)
    # Multiplied onto the grey menu ornament so it reads as warm bronze.
    ornament: tuple[int, int, int] = (255, 255, 255)
    # Data colours of the result screens. ``info`` is also deck A, blue cards and the
    # cool accent of informational panels; ``rival`` is deck B; ``neutral`` is draws;
    # ``violet`` is the readable tint of black cards.
    info: tuple[int, int, int] = (105, 172, 225)
    rival: tuple[int, int, int] = (226, 100, 103)
    neutral: tuple[int, int, int] = (176, 164, 146)
    violet: tuple[int, int, int] = (190, 176, 215)


PALETTE = Palette()
