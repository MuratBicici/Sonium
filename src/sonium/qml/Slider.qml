import QtQuick
import Ium

// A volume slider that fills from the left. What is shown follows the value like a spring; the sound playing moves as a
// brighter band inside the fill. A click on the icon mutes.
Rectangle {
    id: slider
    property var c                            // the colours
    property string iconFont: ""
    property string name: ""
    property string glyph: ""
    property string picture: ""
    property string mutedWord: ""
    property real value: -1                   // what Windows says; below 0: nothing to set
    property bool muted: false
    property bool open: false                 // the window is open
    property real heard: 0                    // how loud it plays, 0-1
    property real iconSize: 22
    property bool wheel: true                 // false: the wheel scrolls the list
    signal moved(int v)
    signal iconPressed()

    property real target: 0
    property real shown: 0
    property real speed: 0
    property real loud: 0
    property bool mine: false
    property int sent: -1
    readonly property bool held: area.pressed || wait.running || (mine && spring.running)
    onValueChanged: if (!held && value >= 0) target = value
    Component.onCompleted: { if (value >= 0) { target = value; shown = value } }
    function put(v) { target = Math.max(0, Math.min(100, Math.round(v))); mine = true; wait.restart() }
    function send(v) { if (v !== sent) { sent = v; moved(v) } wait.restart() }
    function fromX(x) { return (x - height / 2) / (width - height) * 100 }
    function faded(color, a) { const q = Qt.color(color); return Qt.rgba(q.r, q.g, q.b, a) }

    FrameAnimation {
        id: spring
        running: slider.value >= 0 && (slider.shown !== slider.target || slider.speed !== 0)
        onTriggered: {
            const w = area.dragging ? 42 : 15, t = Math.min(frameTime, 0.05)
            const f = slider.shown - slider.target, b = slider.speed + w * f, e = Math.exp(-w * t)
            let y = slider.target + (f + b * t) * e, h = (slider.speed - w * b * t) * e
            if (y < 0 || y > 100) { y = y < 0 ? 0 : 100; h = 0 }
            if (Math.abs(y - slider.target) < 0.05 && Math.abs(h) < 1) { y = slider.target; h = 0 }
            slider.shown = y; slider.speed = h
            if (slider.mine) { slider.send(Math.round(y)); if (h === 0 && !area.pressed) { slider.mine = false; slider.sent = -1 } }
        }
    }
    onOpenChanged: if (!open && mine) { send(target); shown = target; speed = 0; mine = false; sent = -1 }
    Timer { id: wait; interval: 800; onTriggered: if (!slider.held && slider.value >= 0) slider.target = slider.value }
    FrameAnimation {
        running: slider.open && (slider.loud > 0.004 || slider.heard > 0.004)
        onTriggered: {
            const h = slider.muted ? 0 : slider.heard
            slider.loud += (h - slider.loud) * (1 - Math.exp(-(h > slider.loud ? 26 : 7) * Math.min(frameTime, 0.05)))
        }
    }

    radius: 17; color: c.surface; opacity: value >= 0 ? 1 : 0.45
    Rectangle {
        id: fill
        height: parent.height; radius: parent.radius
        width: slider.height + (slider.width - slider.height) * (slider.value >= 0 ? slider.shown : 0) / 100
        color: slider.muted || slider.shown < 0.5 ? slider.c.border : Qt.tint(slider.c.accent, slider.faded(slider.c.base, 0.16))
        Behavior on color { ColorAnimation { duration: 200 } }
        Rectangle {  // the sound playing
            height: parent.height; radius: parent.radius; width: slider.height + (fill.width - slider.height) * Math.min(1, slider.loud)
            color: slider.c.accent; opacity: slider.muted || slider.shown < 0.5 ? 0 : Math.min(1, slider.loud * 6)
        }
    }
    component Words: Item {
        id: words
        property color ink
        width: slider.width; height: slider.height
        Text {
            width: slider.height + 4; height: parent.height; visible: slider.picture === ""; text: slider.glyph; color: words.ink
            font { family: slider.iconFont; pixelSize: 16 } horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
        Text {
            x: slider.height + 6; width: parent.width - x - 64; anchors.verticalCenter: parent.verticalCenter
            text: slider.name; color: words.ink; elide: Text.ElideRight; textFormat: Text.PlainText
            font { family: "Segoe UI Variable"; pixelSize: 13; weight: Font.DemiBold }
        }
        Text {
            readonly property bool inside: fill.width > words.width - 62
            x: (inside ? fill.width : words.width) - 16 - width
            Behavior on x { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
            anchors.verticalCenter: parent.verticalCenter
            text: slider.value < 0 ? "–" : slider.muted ? slider.mutedWord : i18n.t.percent.replace("{value}", Math.round(slider.shown)); color: words.ink
            font { family: "Segoe UI Variable"; pixelSize: 13; weight: Font.DemiBold }
        }
    }
    // Light letters only outside the fill, dark ones only on it: one under the other would shine through at the edges and while fading
    Item { x: fill.width; width: slider.width - x; height: parent.height; clip: true; Words { x: -parent.x; ink: slider.c.text } }
    Item { width: fill.width; height: parent.height; clip: true; Words { ink: slider.muted || slider.shown < 0.5 ? slider.c.text : slider.c.base } }
    Crisp {
        x: (slider.height + 4 - width) / 2; anchors.verticalCenter: parent.verticalCenter
        size: slider.iconSize; source: slider.picture
        opacity: slider.muted ? 0.4 : 1
        Behavior on opacity { NumberAnimation { duration: 160 } }
    }
    MouseArea {
        id: area
        objectName: "sliderArea"
        anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; enabled: slider.value >= 0; preventStealing: true
        property real startX: 0
        property bool dragging: false
        property bool onIcon: false
        onPressed: e => { startX = e.x; dragging = false; onIcon = e.x < slider.height; if (!onIcon) slider.put(slider.fromX(e.x)) }
        onPositionChanged: e => { if (pressed && (dragging || Math.abs(e.x - startX) > 4)) { dragging = true; slider.put(slider.fromX(e.x)) } }
        onReleased: { if (onIcon && !dragging) slider.iconPressed(); dragging = false }
        onCanceled: dragging = false
        onWheel: e => { if (slider.wheel) slider.put(slider.target + (e.angleDelta.y > 0 ? 1 : -1) * settings.values.wheel); else e.accepted = false }
    }
}
