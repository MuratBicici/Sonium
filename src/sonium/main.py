"""Puts the engine, the mixer and the window together."""

from pathlib import Path
from typing import ClassVar

from iumkit.manifest import Manifest
from iumkit.module import Module, run
from iumkit.paths import module_root
from PySide6.QtCore import QRect, Slot
from PySide6.QtGui import QCursor, QGuiApplication

from .mixer import Mixer

HERE = Path(__file__).resolve().parent
WIDTH, HEIGHT = 372, 760  # the card is 340 wide and only as tall as its rows; the window leaves it room to grow


def place(anchor: QRect, screen: QRect) -> tuple[QRect, dict]:
    """Under (or over) the anchor, on the side of the screen that is closer. Both in the same coordinates."""
    width, height = min(WIDTH, screen.width()), min(HEIGHT, screen.height())
    below = anchor.center().y() > screen.center().y()
    left = max(screen.left(), min(anchor.center().x() - width // 2, screen.right() + 1 - width))
    top = screen.bottom() + 1 - height if below else screen.top()
    return QRect(left, top, width, height), {"fromBottom": below, "pointX": anchor.center().x() - left}


class Sonium(Module):
    defaults: ClassVar[dict] = {"shortcut": "ctrl+alt+s", "wheel": 2, "system_sounds": True}

    def __init__(self, qt, manifest=None, folder=HERE, host=None, mixer=None) -> None:
        super().__init__(qt, manifest or Manifest.load(HERE / "module.json"), folder, host=host)
        self.mixer = mixer or Mixer(module_root(self.manifest.id), self.i18n)
        self.settings.changed.connect(lambda _key: self._options())
        self._options()

    def _options(self) -> None:
        self.mixer.step, self.mixer.system_sounds = self.settings.get("wheel"), self.settings.get("system_sounds")

    def context(self):
        return {"mixer": self.mixer, "sonium": self}

    def area(self, command: str):
        if command != "settings":
            self.mixer.watch(True)
        if self.anchor is not None:  # the bar piece that was clicked
            screen = QGuiApplication.screenAt(self.anchor.center()) or QGuiApplication.primaryScreen()
            return place(self.anchor, screen.availableGeometry())
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        free = screen.availableGeometry()
        icon = self.tray.geometry() if self.tray else QRect()
        if icon.isValid() and screen.geometry().contains(icon.center()):
            return place(icon, free)
        corner = free.topRight()  # the bar's right capsule, where the speaker sits
        return place(QRect(corner.x() - 200, corner.y(), 1, 1), free)

    @Slot()
    def closed(self) -> None:
        super().closed()
        self.mixer.watch(False)

    def stop(self) -> None:
        self.mixer.stop()
        super().stop()


def main() -> int:
    return run(Sonium, HERE)
