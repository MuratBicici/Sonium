"""What QML sees: the main volume, the output devices, the apps' own volumes and how loud each is; and what QML asks.

Windows is read on a thread of its own (the audio objects belong to it): the main volume always, five times a second, so
the bar's ring follows the keyboard's volume keys; the devices every two seconds; the apps and the levels only while the
window is open. Program icons are made on another, single-threaded worker and kept as PNG files.
"""

import hashlib
import logging
import queue
import threading
import time
from pathlib import Path

from PySide6.QtCore import Property, QAbstractListModel, QByteArray, QModelIndex, QObject, Qt, Signal, Slot

from .windows import WINDOWS, device_kind, program_name

log = logging.getLogger("sonium")


class Rows(QAbstractListModel):
    """A list for QML whose rows are moved, changed and taken out one by one, so it animates instead of being rebuilt."""

    def __init__(self, roles: tuple[str, ...]) -> None:
        super().__init__()
        self.roles, self.rows = roles, []

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: QByteArray(role.encode()) for i, role in enumerate(self.roles)}

    def rowCount(self, parent=QModelIndex()):  # noqa: B008
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self.rows):
            return None
        number = role - Qt.ItemDataRole.UserRole
        return self.rows[index.row()].get(self.roles[number], "") if 0 <= number < len(self.roles) else None

    def apply(self, rows: list[dict]) -> None:
        wanted = {r["key"] for r in rows}
        for i in reversed(range(len(self.rows))):
            if self.rows[i]["key"] not in wanted:
                self.beginRemoveRows(QModelIndex(), i, i)
                del self.rows[i]
                self.endRemoveRows()
        for i, row in enumerate(rows):
            at = next((j for j in range(i, len(self.rows)) if self.rows[j]["key"] == row["key"]), -1)
            if at < 0:
                self.beginInsertRows(QModelIndex(), i, i)
                self.rows.insert(i, row)
                self.endInsertRows()
                continue
            if at != i:
                self.beginMoveRows(QModelIndex(), at, at, QModelIndex(), i)
                self.rows.insert(i, self.rows.pop(at))
                self.endMoveRows()
            if self.rows[i] != row:
                self.rows[i] = row
                self.dataChanged.emit(self.index(i), self.index(i))


class Worker(threading.Thread):
    """Reads and writes Windows' sound. publish(kind, value): "master", "devices" ((list, default id)), "apps", "levels"."""

    def __init__(self, publish, make) -> None:
        super().__init__(daemon=True, name="Sonium sound")
        self.publish = publish
        self._make = make
        self.watching = threading.Event()
        self._asked: dict = {}
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stopped = False

    def ask(self, what: str, key: str, value) -> None:
        with self._lock:
            self._asked[(what, key)] = value
        self._wake.set()

    def watch(self, on: bool) -> None:
        (self.watching.set if on else self.watching.clear)()
        self._wake.set()

    def stop(self) -> None:
        self._stopped = True
        self._wake.set()

    def run(self) -> None:
        if WINDOWS:
            from .windows import com

            com()
        sound, failed, failures = None, "", 0
        read_devices = read_apps = 0.0
        while not self._stopped:
            try:
                if sound is None:
                    sound = self._make()
                    read_devices = 0.0
                with self._lock:
                    asked, self._asked = self._asked, {}
                for (what, key), value in asked.items():
                    if what == "device":
                        sound.choose(key)
                        read_devices = read_apps = 0.0
                    else:
                        sound.write(key, value if what == "volume" else None, value if what == "muted" else None)
                        read_apps = 0.0 if what == "muted" else read_apps
                now = time.monotonic()
                if now - read_devices > 2:
                    read_devices = now
                    self.publish("devices", sound.devices())
                self.publish("master", sound.master())
                watching = self.watching.is_set()
                if watching and now - read_apps > 0.5:
                    read_apps = now
                    self.publish("apps", sound.apps())
                if watching:
                    self.publish("levels", sound.levels())
                failed, failures = "", 0
                self._wake.wait(0.033 if watching else 0.2)
                self._wake.clear()
            except Exception as error:  # noqa: BLE001  (a device pulled out just then: start again with the next one)
                if str(error) != failed:
                    failed = str(error)
                    log.warning("The sound could not be read: %s: %s", type(error).__name__, error)
                sound = None
                failures += 1
                if failures == 2:  # not a device changing over: nothing to show, rather than what was true before
                    self.publish("master", {"volume": -1, "muted": False})
                    self.publish("devices", ([], ""))
                    self.publish("apps", [])
                self._wake.wait(1)
                self._wake.clear()


class Icons(threading.Thread):
    """Program icons as PNG files, made once each on a single-threaded worker of their own."""

    def __init__(self, folder: Path, made, picture=None) -> None:
        super().__init__(daemon=True, name="Sonium icons")
        self.folder, self.made = folder, made
        self._picture = picture
        self.jobs: queue.Queue = queue.Queue()
        self._asked: set[str] = set()

    def file(self, exe: str) -> Path:
        return self.folder / (hashlib.sha1(exe.lower().encode()).hexdigest()[:16] + ".png")

    def want(self, exe: str) -> str:
        """The icon's address if it is made; otherwise it is asked for and comes with made(exe, address)."""
        path = self.file(exe)
        if path.is_file():
            return path.as_uri()
        if exe not in self._asked:
            self._asked.add(exe)
            self.jobs.put(exe)
        return ""

    def stop(self) -> None:
        self.jobs.put(None)

    def run(self) -> None:
        picture = self._picture
        if picture is None:
            if not WINDOWS:
                return
            from .windows import com, program_icon

            com(sta=True)
            picture = program_icon
        while (exe := self.jobs.get()) is not None:
            try:
                data = picture(exe)
                if data:
                    self.folder.mkdir(parents=True, exist_ok=True)
                    path = self.file(exe)
                    path.write_bytes(data)
                    self.made(exe, path.as_uri())
            except Exception as error:  # noqa: BLE001  (one program's icon; the row keeps its glyph)
                log.debug("No icon for %s: %s", exe, error)


class Mixer(QObject):
    changed = Signal()                  # the main volume or the devices
    levels = Signal("QVariantMap")      # how loud: "master" and every app's key, 0-1, while the window is open
    _from_worker = Signal(str, object)
    _icon_made = Signal(str, str)

    def __init__(self, folder: Path, i18n, make=None, picture=None) -> None:
        super().__init__()
        self.i18n = i18n
        self.step, self.system_sounds = 2, True  # the user's choice, set by the module
        self.apps = Rows(("key", "name", "icon", "exe", "volume", "muted", "system"))
        self._master = {"volume": -1, "muted": False}
        self._devices: list = []
        self._held: dict[str, float] = {}   # what the user just set: Windows' older answer does not undo it
        self._from_worker.connect(self._took)
        self._icon_made.connect(self._got_icon)
        self.icons = Icons(folder / "icons", self._icon_made.emit, picture)
        self.worker = Worker(self._from_worker.emit, make or self._windows)
        self.icons.start()
        self.worker.start()

    @staticmethod
    def _windows():
        from .windows import Sound

        return Sound()

    # --- from the worker ---
    def _fresh(self, key: str) -> bool:
        return time.monotonic() - self._held.get(key, 0) > 0.8

    def _took(self, kind: str, value) -> None:
        if kind == "master":
            if self._fresh("master") and value != self._master:
                self._master = value
                self.changed.emit()
        elif kind == "devices":
            found, default = value
            devices = [{"id": d, **device_kind(name), "chosen": d == default} for d, name in found]
            if devices != self._devices and self._fresh("device"):
                self._devices = devices
                self.changed.emit()
        elif kind == "apps":
            rows = []
            for app in value:
                system = app["key"] == "system"
                if system and not self.system_sounds:
                    continue
                old = next((r for r in self.apps.rows if r["key"] == app["key"]), None)
                held = old is not None and not self._fresh(app["key"])
                rows.append({"key": app["key"], "name": self.i18n.text("system_sounds") if system else program_name(app["exe"]),
                             "icon": "" if system else self.icons.want(app["exe"]), "exe": app["exe"],
                             "volume": old["volume"] if held else app["volume"], "muted": old["muted"] if held else app["muted"], "system": system})
            rows.sort(key=lambda r: (r["system"], r["name"].casefold()))
            self.apps.apply(rows)
        elif kind == "levels":
            self.levels.emit(value)

    def _got_icon(self, exe: str, url: str) -> None:
        self.apps.apply([{**r, "icon": url} if r["exe"] == exe else r for r in self.apps.rows])

    # --- for QML ---
    master = Property("QVariantMap", lambda self: self._master, notify=changed)
    devices = Property("QVariantList", lambda self: self._devices, notify=changed)
    appList = Property(QObject, lambda self: self.apps, constant=True)

    @Slot(str, int)
    def setVolume(self, key: str, percent: int) -> None:
        percent = max(0, min(100, int(percent)))
        self._held[key] = time.monotonic()
        self.worker.ask("volume", key, percent)
        if key == "master":
            if self._master.get("volume") != percent:
                self._master = {**self._master, "volume": percent}
                self.changed.emit()
        else:
            self.apps.apply([{**r, "volume": percent} if r["key"] == key else r for r in self.apps.rows])

    @Slot(str, bool)
    def setMuted(self, key: str, on: bool) -> None:
        self._held[key] = time.monotonic()
        self.worker.ask("muted", key, bool(on))
        if key == "master":
            self._master = {**self._master, "muted": bool(on)}
            self.changed.emit()
        else:
            self.apps.apply([{**r, "muted": bool(on)} if r["key"] == key else r for r in self.apps.rows])

    @Slot(str)
    def choose(self, device_id: str) -> None:
        self._held["device"] = time.monotonic()
        self.worker.ask("device", device_id, True)
        self._devices = [{**d, "chosen": d["id"] == device_id} for d in self._devices]
        self.changed.emit()

    # --- for Python: the window, Questium ---
    @Slot(int)
    def nudge(self, steps: int) -> None:
        """The bar's wheel: `step` points a notch; two, as Windows' volume keys do, unless the user chose otherwise."""
        if self._master.get("volume", -1) >= 0:
            self.setVolume("master", self._master["volume"] + self.step * steps)

    def volume(self) -> int:
        return int(self._master.get("volume", -1))

    def muted(self) -> bool:
        return bool(self._master.get("muted"))

    def watch(self, on: bool) -> None:
        self.worker.watch(on)

    def stop(self) -> None:
        self.worker.stop()
        self.icons.stop()
