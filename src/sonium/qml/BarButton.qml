import QtQuick
import Ium

// Sonium's bar piece: a speaker and a thin ring that is the main volume, as the author's YASB bar had it. Crossed out while
// muted. A click opens Sonium under it, a right click mutes, the wheel turns the volume.
Item {
    id: button
    objectName: "soniumVolume"
    readonly property var master: mixer.master
    readonly property bool muted: !!master.muted
    readonly property color ink: hover.hovered ? theme.colors.accent : muted ? theme.colors.muted : theme.colors.text
    readonly property string path: "M4 9.5 H7.5 L12 5.5 V18.5 L7.5 14.5 H4 Z" + (muted ? " M16 9.5 L21 14.5 M21 9.5 L16 14.5" : " M15.5 9.2 A4 4 0 0 1 15.5 14.8 M18.2 6.8 A7.5 7.5 0 0 1 18.2 17.2")
    property real shownVolume: Math.max(0, master.volume)
    Behavior on shownVolume { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
    implicitWidth: 3 + 17 + 4 + 18 + 5  // ink 6 px in from either edge, as in the pieces beside it
    height: bar.height
    HoverHandler { id: hover }
    Crisp {
        id: glyph
        x: 3; anchors.verticalCenter: parent.verticalCenter
        size: 17
        source: "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="' + button.path
            + '" fill="none" stroke="' + String(Qt.rgba(button.ink.r, button.ink.g, button.ink.b, 1)) + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
        scale: mouse.pressed ? 0.88 : 1
        Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
    }
    Crisp {  // the volume, the size of Vitalium's rings
        id: ring
        objectName: "ring"
        readonly property color ground: theme.colors.text
        readonly property color part: button.muted ? theme.colors.muted : theme.colors.text
        readonly property real round: 2 * Math.PI * 8.5
        x: glyph.x + glyph.width + 4; anchors.verticalCenter: parent.verticalCenter
        size: 18
        source: "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
            + '<circle cx="12" cy="12" r="8.5" fill="none" stroke="' + ground + '" stroke-opacity="0.28" stroke-width="3.4"/>'
            + (button.shownVolume < 0.5 ? "" : '<circle cx="12" cy="12" r="8.5" fill="none" stroke="' + part + '" stroke-width="3.4" stroke-linecap="round" stroke-dasharray="'
                + (round * Math.round(button.shownVolume) / 100).toFixed(2) + " " + round.toFixed(2) + '" transform="rotate(-90 12 12)"/>') + "</svg>")
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: Qt.PointingHandCursor
        onClicked: e => {
            if (e.button === Qt.RightButton) { mixer.setMuted("master", !button.muted); return }
            const p = button.mapToGlobal(0, 0)
            module.open("show", p.x, p.y, button.width, button.height)
        }
        onWheel: e => mixer.nudge(e.angleDelta.y > 0 ? 1 : -1)
    }
}
