# Sonium

Sound for Windows: the main volume, the output devices and every app's own volume. Part of the ium family; runs on its own
or inside Corium, where its speaker sits on the bar.

- **The main volume**, with how loud it plays right now moving inside the slider. A click on the speaker mutes.
- **The outputs**: speakers, headphones, a monitor; a click makes one the default.
- **The apps** that make sound, each with its own volume, icon and level, and a click on its icon to mute it. An app that plays
  on more than one device is one row; a browser view inside an app (WebView2) counts as that app.
- **On the bar** (inside Corium): a speaker and a thin ring that is the main volume. A click opens Sonium under it, a right
  click mutes, the wheel turns it two points a step. The ring follows the keyboard's volume keys too.

The main volume is read five times a second so the ring keeps up; the apps and the levels only while the window is open.
Windows' own volume flyout stays as it is.

Open it with Ctrl+Alt+S, from its tray icon, or with `sonium --show`. With Questium in the same Corium, "ses 40" sets the
volume and "sessiz" mutes.

## Settings and updates

How far one turn of the wheel goes, and whether Windows' own sounds are in the list. Alone, the settings also hold the shortcut, the language, the look of the ium family (dark or light, the wallpaper's colours or your
own) and the updates; inside Corium those last two are in Corium's settings.

An installed Sonium looks once a day on GitHub for a new version and changes over while its window is closed. The settings can turn that into a question, or off.
It is a plain download: nothing about you or your computer is sent. Run from source, it looks for nothing.

## Development

    py -3.12 -m venv .venv
    .venv\Scripts\pip install -e ..\iumkit -e .[dev]
    .venv\Scripts\python -m sonium --show
    .venv\Scripts\python -m pytest -q
    .venv\Scripts\pyinstaller --noconfirm packaging\sonium.spec

The tests use a made-up Windows sound: they read nothing and change nothing. `tools/make_icon.py` draws the icon.

MIT licence. See THIRD_PARTY.md for the software in the released files and the methods adapted from YASB.
