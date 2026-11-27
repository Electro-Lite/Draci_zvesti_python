# Bundled UI fonts

Both fonts are licensed under the SIL Open Font License 1.1 (see the `OFL-*.txt`
files here), which allows bundling them with the game. They are loaded by
`theme.bundled_font` in `py_game/theme.py`; if a file is missing the game falls back to pygame's default
font.

| File | Used for | Source |
| --- | --- | --- |
| `SourceSans3-Medium.otf` | all body text, buttons and labels | https://github.com/adobe-fonts/source-sans (Source Sans 3, Medium) |
| `EBGaramond-SemiBold.ttf` | screen titles and panel headings | https://github.com/octaviopardo/EBGaramond12 (EB Garamond, SemiBold) |

Both cover every Czech letter and the symbols the UI draws (`× · … • → ▲ ▼`).
EB Garamond lacks `✓`, so do not use that symbol in headings.
