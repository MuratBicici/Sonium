"""Sonium's parts without a window: device names, the mixer with a made-up Windows, the icons, the place of the window."""

import time

from fake import FakeSound, Words, a_png
from PySide6.QtCore import QRect

from sonium.main import HEIGHT, WIDTH, place
from sonium.mixer import Mixer
from sonium.windows import device_kind


def wait(qt, done, seconds=3.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        qt.processEvents()
        if done():
            return True
        time.sleep(0.01)
    return False


def test_device_names_read_well():
    assert device_kind("Kulaklıklar (MyAP3 - Find My)") == {"kind": "headphones", "name": "MyAP3 - Find My", "detail": "Kulaklıklar"}
    assert device_kind("Speakers (Realtek(R) Audio)") == {"kind": "speakers", "name": "Speakers", "detail": "Realtek(R) Audio"}
    assert device_kind("LG ULTRAGEAR (NVIDIA High Definition Audio)")["kind"] == "display"
    assert device_kind("LG ULTRAGEAR (NVIDIA High Definition Audio)")["name"] == "LG ULTRAGEAR"
    assert device_kind("Steam Streaming Speakers") == {"kind": "speakers", "name": "Steam Streaming Speakers", "detail": ""}


def test_the_window_opens_under_the_button():
    screen = QRect(0, 36, 1707, 1031)
    rect, props = place(QRect(1500, 4, 54, 28), screen)
    assert rect.width() == WIDTH and rect.height() == HEIGHT and rect.top() == 36
    assert rect.left() + props["pointX"] == QRect(1500, 4, 54, 28).center().x() and not props["fromBottom"]
    rect, _ = place(QRect(1690, 4, 10, 28), screen)
    assert rect.right() == screen.right()


def test_the_mixer_reads_and_sets(qt, tmp_path):
    sound = FakeSound()
    icons = []
    mixer = Mixer(tmp_path, Words(), make=lambda: sound, picture=lambda exe: icons.append(exe) or a_png())
    assert wait(qt, lambda: mixer.master["volume"] == 38 and len(mixer.devices) == 3)
    first = mixer.devices[0]
    assert (first["name"], first["kind"], first["chosen"]) == ("Galaxy Buds", "headphones", True)
    assert mixer.apps.rows == []  # the apps are read only while the window is open
    levels = []
    mixer.levels.connect(levels.append)
    mixer.watch(True)
    assert wait(qt, lambda: len(mixer.apps.rows) == 3 and levels)
    assert [r["name"] for r in mixer.apps.rows] == ["Chrome", "Spotify", "System sounds"]  # by name, the system sounds last
    assert wait(qt, lambda: all(r["icon"] for r in mixer.apps.rows if not r["system"]))
    assert sorted(icons) == [r"C:\p\Spotify.exe", r"C:\p\chrome.exe"]
    mixer.setVolume("master", 55)
    assert mixer.master["volume"] == 55  # shown at once
    mixer.setVolume(r"c:\p\spotify.exe", 20)
    mixer.setMuted(r"c:\p\chrome.exe", True)
    mixer.choose("{s}")
    assert [d["chosen"] for d in mixer.devices] == [False, True, False]
    assert wait(qt, lambda: ("choose", "{s}") in sound.done and ("write", r"c:\p\chrome.exe", None, True) in sound.done)
    assert ("write", "master", 55, None) in sound.done and ("write", r"c:\p\spotify.exe", 20, None) in sound.done
    spotify = next(r for r in mixer.apps.rows if r["name"] == "Spotify")
    assert spotify["volume"] == 20
    mixer.nudge(-2)
    assert mixer.master["volume"] == 51
    assert wait(qt, lambda: ("write", "master", 51, None) in sound.done)
    sound.main["volume"] = 70  # the keyboard's volume keys: the ring follows within a fifth of a second
    mixer._held.clear()
    assert wait(qt, lambda: mixer.volume() == 70)
    mixer.step, mixer.system_sounds = 5, False  # the settings
    mixer.nudge(1)
    assert mixer.volume() == 75
    assert wait(qt, lambda: [r["name"] for r in mixer.apps.rows] == ["Chrome", "Spotify"])
    mixer.watch(False)
    mixer.stop()


def test_icons_already_made_are_not_made_again(qt, tmp_path):
    made = []
    first = Mixer(tmp_path, Words(), make=FakeSound, picture=lambda exe: made.append(exe) or a_png())
    first.watch(True)
    assert wait(qt, lambda: len(made) == 2)
    first.stop()
    again = []
    second = Mixer(tmp_path, Words(), make=FakeSound, picture=lambda exe: again.append(exe) or a_png())
    second.watch(True)
    assert wait(qt, lambda: len(second.apps.rows) == 3 and all(r["icon"] for r in second.apps.rows if not r["system"]))
    assert again == []
    second.stop()


def test_a_webview_inside_an_app_counts_as_that_app():
    from sonium.windows import Sound

    sound = Sound.__new__(Sound)  # without Windows' objects: only the process walk
    paths = {10: r"C:\Groovium\groovium.exe", 11: r"C:\EdgeWebView\msedgewebview2.exe", 12: r"C:\EdgeWebView\msedgewebview2.exe", 20: r"C:\x\other.exe"}
    sound._exe = paths.get
    sound._parents = lambda: {12: 11, 11: 10, 10: 1}
    assert sound._owner(12, paths[12]) == paths[10]
    assert sound._owner(20, paths[20]) == paths[20]
    sound._parents = lambda: {12: 11}
    assert sound._owner(12, paths[12]) == paths[12]  # nobody else holds it: it keeps its own name
