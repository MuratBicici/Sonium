"""Sonium's window and bar button inside a host, on Qt's offscreen platform, with a made-up Windows: nothing real is read or changed."""

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

from iumkit.manifest import Manifest

from sonium.main import HERE

SCRIPT = """
    import json, sys, time
    from pathlib import Path
    import iumkit
    import iumkit.outside
    from PySide6.QtCore import Property, QObject, QPoint, QPointF, Qt, QUrl, qInstallMessageHandler
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlComponent, QQmlContext, QQmlEngine
    from PySide6.QtQuick import QQuickWindow
    from PySide6.QtTest import QTest
    app = QGuiApplication([])
    warnings = []
    qInstallMessageHandler(lambda kind, where, text: warnings.append(text))
    sys.path.insert(0, sys.argv[1])
    iumkit.outside.OutsideClicks.start = lambda self: None  # it reads the real mouse: a click on the real screen would close this window
    from fake import FakeSound, a_png
    from iumkit.i18n import I18n
    from iumkit.paths import module_root
    from iumkit.theme import Theme
    from sonium.main import HERE, Sonium
    from sonium.mixer import Mixer

    class Host:
        theme = Theme()
        def neighbour(self, module_id):
            return None

    class Bar(QObject):
        height = Property(int, lambda self: 28, constant=True)

    def events(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.processEvents()

    def tree(item):
        yield item
        for child in item.childItems():
            yield from tree(child)

    def click(window, item, x=None, y=None, button=Qt.MouseButton.LeftButton):
        point = item.mapToScene(QPointF(item.width() / 2 if x is None else x, item.height() / 2 if y is None else y)).toPoint()
        QTest.mouseClick(window, button, Qt.KeyboardModifier.NoModifier, point)
        events(0.25)

    sound = FakeSound()
    mixer = Mixer(module_root("sonium"), I18n(HERE / "lang", "tr"), make=lambda: sound, picture=lambda exe: a_png())
    module = Sonium(app, host=Host(), mixer=mixer)
    module.settings.set("language", "tr")
    events(0.4)
"""


def run(tmp_path, body: str) -> dict:
    script = tmp_path / "offscreen.py"
    script.write_text(textwrap.dedent(SCRIPT) + textwrap.dedent(body), encoding="utf-8")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QPA_FONTDIR": "C:/Windows/Fonts", "IUM_HOME": str(tmp_path / "ium"), "PYTHONIOENCODING": "utf-8"}
    done = subprocess.run([sys.executable, str(script), str(Path(__file__).parent)], env=env, capture_output=True, text=True, encoding="utf-8", timeout=90, check=False)
    assert done.returncode == 0, done.stderr
    result = json.loads(done.stdout.strip().splitlines()[-1])
    assert result.pop("warnings") == [], done.stdout
    return result


def test_manifest_brings_the_button_between_the_rings_and_the_bell():
    manifest = Manifest.load(HERE / "module.json")
    assert [(p.id, p.capsule, p.order) for p in manifest.bar] == [("volume", "right", 25)]
    assert all((HERE / p.qml).is_file() for p in manifest.bar)


def test_the_window(tmp_path):
    result = run(tmp_path, """
        module.handle("show")
        events(1.4)
        root = module.window.root()
        window = root.window()
        named = lambda name: next(i for i in tree(root) if i.objectName() == name)
        sliders = lambda name: next(i for i in tree(root) if i.objectName() == name)
        result = {"devices": [i.objectName() for i in tree(root) if i.objectName().startswith("device ")],
                  "apps": [i.objectName() for i in tree(root) if i.objectName().startswith("app ")]}
        master = named("master")
        click(window, master, 40 + (master.width() - 54) * 0.5)  # the middle of the main slider
        click(window, master, 20)                                # its icon: mute
        spotify = named("app Spotify")
        click(window, spotify, spotify.width() - 30)
        click(window, named("device Speakers"))
        events(1.2)
        result["done"] = sound.done
        result["shown"] = [mixer.master, [d["chosen"] for d in mixer.devices]]
        window.grabWindow().save(sys.argv[1] + "/../window.png") if len(sys.argv) > 2 else None
        click(window, named("settingsButton"))
        events(0.4)
        result["settings"] = named("backButton").isVisible()
        root.dismiss()
        events(0.6)
        result["watching after"] = mixer.worker.watching.is_set()
        result["warnings"] = [w for w in warnings if "qml" in w.lower()]
        module.stop()
        print(json.dumps(result, ensure_ascii=False))
    """)
    assert result["devices"] == ["device Galaxy Buds", "device Speakers", "device LG ULTRAGEAR"]
    assert result["apps"] == ["app Chrome", "app Spotify", "app Sistem sesleri"]
    writes = [d for d in result["done"] if d[0] == "write"]
    middle = [d for d in writes if d[1] == "master" and d[2] is not None][-1]  # the slider springs there: the steps on the way are sent too
    assert 45 <= middle[2] <= 55
    assert ["write", "master", None, True] in writes
    assert any(d[1] == "c:\\p\\spotify.exe" and d[2] is not None and d[2] > 80 for d in writes)
    assert ["choose", "{s}"] in result["done"]
    assert result["shown"][0]["muted"] and result["shown"][1] == [False, True, False]
    assert result["settings"]
    assert result["watching after"] is False


def test_the_bar_button_shows_the_volume_mutes_and_turns(tmp_path):
    result = run(tmp_path, """
        opened = []
        module.open_at = lambda command, anchor: opened.append(command)
        engine = QQmlEngine()
        engine.addImportPath(str(Path(iumkit.__file__).parent / "qml"))
        context = QQmlContext(engine.rootContext())
        for name, value in {**module.piece_context(), "bar": Bar()}.items():
            context.setContextProperty(name, value)
        window = QQuickWindow()
        window.resize(200, 36)
        component = QQmlComponent(engine, QUrl.fromLocalFile(str(HERE / module.manifest.bar[0].qml)))
        button = component.create(context)
        if button is None:
            raise SystemExit(component.errorString())
        button.setParentItem(window.contentItem())
        window.show()
        events(0.6)
        result = {"width": button.width(), "volume": button.property("shownVolume")}
        click(window, button)
        click(window, button, button=Qt.MouseButton.RightButton)
        point = button.mapToScene(QPointF(20, 14)).toPoint()
        for _ in range(3):
            QTest.mouseMove(window, point)
            from PySide6.QtGui import QWheelEvent
            from PySide6.QtCore import QPoint as P
            event = QWheelEvent(QPointF(point), QPointF(window.mapToGlobal(point)), P(0, 0), P(0, 120), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
            QGuiApplication.sendEvent(window, event)
            events(0.1)
        events(0.6)
        result["opened"] = opened
        result["done"] = sound.done
        result["warnings"] = [w for w in warnings if "qml" in w.lower()]
        module.stop()
        print(json.dumps(result, ensure_ascii=False))
    """)
    assert result["width"] > 40 and result["volume"] == 38
    assert result["opened"] == ["show"]
    assert ["write", "master", None, True] in result["done"]
    assert ["write", "master", 44, None] in result["done"]  # three steps of two
