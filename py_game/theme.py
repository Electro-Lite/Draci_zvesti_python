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


PALETTE = Palette()
