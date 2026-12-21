"""python tools/make_icon.py   ->   src/sonium/icon.png and packaging/sonium.ico"""

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen

HERE = Path(__file__).resolve().parent.parent


def gradient(x1, y1, x2, y2, first, last):
    g = QLinearGradient(x1, y1, x2, y2)
    g.setColorAt(0, QColor(first))
    g.setColorAt(1, QColor(last))
    return g


def draw(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 256, size / 256)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(gradient(0, 0, 256, 256, "#2a2f52", "#12141f"))
    p.drawRoundedRect(QRectF(8, 8, 240, 240), 58, 58)
    # a speaker sending out three arcs of sound
    p.setBrush(gradient(50, 80, 140, 190, "#949edb", "#ba94db"))
    speaker = QPainterPath()
    speaker.moveTo(52, 100)
    speaker.lineTo(88, 100)
    speaker.lineTo(132, 62)
    speaker.lineTo(132, 194)
    speaker.lineTo(88, 156)
    speaker.lineTo(52, 156)
    speaker.closeSubpath()
    p.drawPath(speaker)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for n, (radius, colour) in enumerate(((30, "#ba94db"), (54, "#d6a9d9"), (78, "#f4c6d7"))):
        pen = QPen(QColor(colour), 13 - n * 2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(QRectF(140 - radius, 128 - radius, 2 * radius, 2 * radius), -45 * 16, 90 * 16)
    p.end()
    return image


def png(size: int) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    draw(size).save(buffer, "PNG")
    return bytes(buffer.data().data())


app = QGuiApplication(sys.argv)
draw(256).save(str(HERE / "src" / "sonium" / "icon.png"))
sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
pictures = [png(size) for size in sizes]
header, offset = struct.pack("<HHH", 0, 1, len(sizes)), 6 + 16 * len(sizes)
for size, data in zip(sizes, pictures, strict=True):
    header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
    offset += len(data)
(HERE / "packaging" / "sonium.ico").write_bytes(header + b"".join(pictures))
