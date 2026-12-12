# UI style guide

One page. Every value below lives in code; change it there, not in a screen.

## Type
- Body text is Source Sans 3 Medium, headings are EB Garamond SemiBold (`heading=True`, drawn 12 % larger because of its small x-height). Both are bundled in `fonts/`.
- Sizes come from `LayoutMetrics`: `font_caption` (about 14 px at 1280×720, never below 12), `font_small`, `font_normal`, `font_large`. Do not subtract from a size to get a smaller one.
- EB Garamond has no `✓`; do not put it in a heading.

## Colour (`theme.Palette`)
- Surfaces: `background` < `panel` < `panel_alt` (rows, buttons) < `hover`. Text: `text`, `muted`. `accent` is gold.
- **Selection is a border, never a fill:** `selected` is a border colour. Hover is a lighter fill.
- Red, blue and black belong to mana. Green and red also mean win and loss. Result screens use `info` (deck A, blue cards, informational panels), `rival` (deck B), `neutral` (draws) and `violet` (black cards).
- A new colour is a new `Palette` field. Do not write RGB tuples in a screen.

## Shape (`theme.py`)
| Corners | Use | Borders | Use |
| --- | --- | --- | --- |
| `RADIUS_SM` 6 | chips, list rows | `BORDER_HAIRLINE` 1 | panels, rows |
| `RADIUS` 8 | buttons, fields | `BORDER` 2 | buttons, fields, dialogs |
| `RADIUS_LG` 12 | panels, dialogs | `BORDER_SELECTED` 3 | the selected item |
| `RADIUS_TRACK` 3 | scrollbars, sliders, progress | | |

Panels have one neutral border; only a warning panel gets a red edge.

## Layout
- Spacing is `LayoutMetrics.margin` and `.gap`; rows are `.target_height`. Use `columns()` and `vertical_rows()` to split an area.
- **Never place a line with a hand-tuned offset** (`y + 18`, `y += font_normal`). Use `ui.stack.Stack`: each line moves the cursor down by its own measured height, and a row is never shorter than its text. `_panel_header` gives every panel the same heading padding and returns the stack below it.
- **Size a panel from its content.** Write what a panel shows as one function of a `Stack` that either draws or measures (`Stack(..., drawing=False)`, `_measured_height`); the layout asks for each panel's height at the width it gets, and wide columns share one height.
- Settings-style screens are a list of `ui.form.FormRow`s (toggle, choice, slider, dropdown, field, stepper). A control shows its value; a button never carries one.
- Everything text-heavy stops growing at `MAX_SCALE` (1.25). Artwork that should keep growing uses `window_scale`.
- Safety nets, not a design tool: `Button.draw` shrinks a label that overflows, `draw_text_left` shrinks text to 65 % before truncating.

## Copy
- A screen says what it is for in at most one sentence. No text that repeats what a control already shows.
- Caveats ("small sample", "scores are relative") are written once, in the `help_*` strings, and shown by the **How to read** overlay (`show_notes`), not on every screen.
- Page names are plain nouns (Overview, Decks, Matchups, Cards, Notes). Every string exists in English and Czech in `language.py`.
- Nothing is readable only on hover; charts are labelled so a screenshot can be printed.

### Where a text lives
- Text a screen draws is a key in `language.py`, added to `EnglishLanguage` and `CzechLanguage` together and shown with `self.tr("key", name=value)`. Never put a sentence in a screen file, and keep `{placeholders}` identical in both languages. A key that Czech lacks silently shows English, which is how a whole menu once went untranslated.
- Text that a module outside the UI writes (network errors, training service messages, card rules) stays in English there. The screen shows it with `self.translate(text)`, which looks the exact English sentence up in `CzechLanguage.messages`; a sentence with `{name}` parts is a template. Unknown text is shown as it is.
- Do not translate such a message where it is made. It may also travel to the other player, whose language can differ.
- `tests/test_language.py` fails when an English key has no Czech one, when the placeholders differ, and when a card's ability name or rules text is not in `messages`: adding a card needs its Czech text.
- A button that must look dangerous (a delete or stop) says so with `confirm_action(..., destructive=True)`; never decide that from the label text, which is translated.

## Checking a change
```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python -m py_game.visual_review   # screenshots
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python -m py_game.visual_audit --json before.json
# ...change something...
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python -m py_game.visual_audit --compare before.json
```
Look at the screenshots at 1280×720, 1912×1013 (maximised window), 2560×1440 and in Czech (Czech runs longer than English, so check it first). The audit lists text that spills out of its box, overlaps other text, runs off screen or was truncated; read its `--compare` output as "what did I just break", and expect a few false positives (text under a dimmed dialog, content clipped by a scroll area).
