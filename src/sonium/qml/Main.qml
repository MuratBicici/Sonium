import QtQuick
import Ium

// Sonium: the main volume with how loud it plays, the output devices to choose from, and every app's own volume.
Item {
    id: root
    readonly property var t: i18n.t
    readonly property var c: theme.colors
    readonly property string iconFont: ["Segoe Fluent Icons", "Segoe MDL2 Assets"].find(f => Qt.fontFamilies().indexOf(f) >= 0) || "Segoe MDL2 Assets"
    readonly property var master: mixer.master
    readonly property var devices: mixer.devices
    readonly property var glyphs: ({ speakers: "\uE7F5", headphones: "\uE7F6", display: "\uE7F4" })
    property var heard: ({})
    property bool fromBottom: false
    property real pointX: width / 2           // under the button: the card grows from there
    property string panel: ""                 // "" or "settings"
    property bool active: false
    property real shown: 0
    property real arrival: 0

    function faded(color, a) { const q = Qt.color(color); return Qt.rgba(q.r, q.g, q.b, a) }
    function late(i) { const k = Math.max(0, Math.min(1, (arrival - i * 0.06) / 0.6)); return Math.pow(1 - k, 3) }
    function volumeGlyph(v, muted) { return muted ? "\uE74F" : v <= 0 ? "\uE992" : v < 34 ? "\uE993" : v < 67 ? "\uE994" : "\uE995" }

    // --- called by the window ---
    function prepare() { closing.stop(); shown = 0; arrival = 0; heard = {}; panel = ""; active = true; forceActiveFocus(); opening.restart() }
    function dismiss() { if (!active) return; active = false; opening.stop(); closing.restart() }
    function focusLost() { if (active && shown > 0.9) dismiss() }

    ParallelAnimation {
        id: opening
        NumberAnimation { target: root; property: "shown"; to: 1; duration: 420; easing.type: Easing.OutQuint }
        NumberAnimation { target: root; property: "arrival"; from: 0; to: 1; duration: 720 }
    }
    SequentialAnimation {
        id: closing
        NumberAnimation { target: root; property: "shown"; to: 0; duration: 180; easing.type: Easing.InCubic }
        ScriptAction { script: sonium.closed() }
    }
    Connections { target: mixer; function onLevels(v) { root.heard = v } }

    component Words: Text { color: root.c.text; font { family: "Segoe UI Variable"; pixelSize: 13; weight: Font.DemiBold } elide: Text.ElideRight; textFormat: Text.PlainText }
    component Heading: Words { x: 6; font.pixelSize: 12; color: root.c.muted }

    MouseArea { anchors.fill: parent; onClicked: root.dismiss() }
    Rectangle {
        id: card
        objectName: "card"
        width: 340; height: Math.min(root.height - 16, (root.panel ? settingsPage.wanted : body.height) + 28)
        Behavior on height { enabled: root.arrival === 1; NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }
        x: Math.max(8, Math.min(root.width - width - 8, root.pointX - width / 2))
        y: root.fromBottom ? root.height - height - 8 + (1 - root.shown) * 30 : 8 - (1 - root.shown) * 30
        opacity: Math.min(1, root.shown * 1.4); scale: 0.92 + 0.08 * root.shown
        transformOrigin: root.fromBottom ? Item.Bottom : Item.Top
        radius: 26; border { width: 1; color: root.c.border }
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.tint(root.c.base, root.faded(root.c.accent, theme.light ? 0.035 : 0.12)) }
            GradientStop { position: 0.6; color: root.c.base }
        }
        MouseArea { anchors.fill: parent }
        Flickable {
            id: scroller
            readonly property bool long: contentHeight > height + 1
            anchors { fill: parent; margins: 14 }
            opacity: root.panel ? 0 : 1; visible: opacity > 0; enabled: !root.panel
            Behavior on opacity { NumberAnimation { duration: 160 } }
            contentHeight: body.height; clip: long; boundsBehavior: Flickable.StopAtBounds; acceptedButtons: Qt.NoButton
            Column {
                id: body
                width: parent.width; spacing: 8
                Item {
                    width: parent.width; height: 26
                    opacity: 1 - root.late(0)
                    Heading { anchors.verticalCenter: parent.verticalCenter; text: root.t.volume }
                    Pill { objectName: "settingsButton"; icon: "settings"; implicitHeight: 26; anchors { right: parent.right; verticalCenter: parent.verticalCenter } onClicked: root.panel = "settings" }
                }
                Slider {
                    objectName: "master"
                    width: parent.width; height: 54; radius: 20; c: root.c; iconFont: root.iconFont; open: root.active; mutedWord: root.t.muted
                    name: root.t.main; glyph: root.volumeGlyph(root.master.volume, root.master.muted); value: root.master.volume; muted: root.master.muted
                    heard: root.heard.master || 0
                    onMoved: v => mixer.setVolume("master", v)
                    onIconPressed: mixer.setMuted("master", !root.master.muted)
                    opacity: (root.master.volume >= 0 ? 1 : 0.45) * (1 - root.late(0)); transform: Translate { y: root.late(0) * 22 }
                }

                Item { width: 1; height: 1 }
                Heading { text: root.t.output; opacity: 1 - root.late(1) }
                Repeater {
                    model: root.devices.length
                    Rectangle {
                        id: device
                        objectName: "device " + d.name
                        required property int index
                        readonly property var d: root.devices[index] || ({ id: "", name: "", detail: "", kind: "speakers", chosen: false })
                        width: body.width; height: 48; radius: d.chosen ? 20 : deviceMouse.containsMouse ? 18 : 14
                        color: d.chosen ? root.faded(root.c.accent, 0.20) : deviceMouse.containsMouse ? root.c.hover : root.c.surface
                        border { width: d.chosen ? 1.5 : 0; color: root.c.accent }
                        opacity: 1 - root.late(1.5 + index * 0.6); transform: Translate { y: root.late(1.5 + device.index * 0.6) * 22 }
                        scale: deviceMouse.pressed ? 0.975 : 1
                        Behavior on radius { NumberAnimation { duration: 200 } }
                        Behavior on color { ColorAnimation { duration: 160 } }
                        Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                        Text {
                            x: 16; width: 22; anchors.verticalCenter: parent.verticalCenter; horizontalAlignment: Text.AlignHCenter
                            text: root.glyphs[device.d.kind] || root.glyphs.speakers; color: device.d.chosen ? root.c.accent : root.c.text
                            font { family: root.iconFont; pixelSize: 17 }
                        }
                        Column {
                            anchors { left: parent.left; leftMargin: 52; right: tick.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                            Words { width: parent.width; text: device.d.name }
                            Words { width: parent.width; text: device.d.detail; visible: text !== ""; font.pixelSize: 11; font.weight: Font.Normal; color: root.c.muted }
                        }
                        Text {
                            id: tick
                            anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
                            text: "\uE73E"; color: root.c.accent; font { family: root.iconFont; pixelSize: 14 }
                            scale: device.d.chosen ? 1 : 0
                            Behavior on scale { NumberAnimation { duration: 240; easing.type: Easing.OutBack } }
                        }
                        MouseArea { id: deviceMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: if (!device.d.chosen) mixer.choose(device.d.id) }
                    }
                }
                Words { visible: !root.devices.length && root.arrival === 1; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: root.t.no_device; color: root.c.muted }

                Item { width: 1; height: 1 }
                Heading { text: root.t.apps; opacity: 1 - root.late(3); visible: apps.count > 0 }
                Repeater {
                    id: apps
                    model: mixer.appList
                    Slider {
                        id: app
                        objectName: "app " + model.name
                        required property int index
                        required property string key
                        required property var model
                        width: body.width; height: 44; wheel: !scroller.long; c: root.c; iconFont: root.iconFont; open: root.active; mutedWord: root.t.muted
                        name: model.name; picture: model.icon; glyph: model.system ? "\uEA8F" : "\uECAA"; value: model.volume; muted: model.muted
                        heard: root.heard[key] || 0
                        onMoved: v => mixer.setVolume(key, v)
                        onIconPressed: mixer.setMuted(key, !model.muted)
                        opacity: (model.volume >= 0 ? 1 : 0.45) * (1 - root.late(3.4 + app.index * 0.6)); transform: Translate { y: root.late(3.4 + app.index * 0.6) * 13 }
                    }
                }
            }
        }
        Edges { flick: scroller; fades: false }
        Rectangle {  // more below
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 1 }
            height: 64; radius: 25; opacity: !root.panel && scroller.long && !scroller.atYEnd ? 1 : 0; visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 180 } }
            gradient: Gradient { GradientStop { position: 0; color: root.faded(root.c.base, 0) } GradientStop { position: 0.75; color: root.c.base } }
            Text { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 8 } text: "\uE70D"; color: root.c.accent; font { family: root.iconFont; pixelSize: 12 } }
        }

        SettingsPage {  // ---------- settings ----------
            id: settingsPage
            objectName: "settingsPage"
            x: 14; y: 14; width: parent.width - 28; height: parent.height - 28; titleSize: 17; spacing: 12; settingsCorner: 16
            visible: opacity > 0; opacity: root.panel ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 160 } }
            onBack: { root.panel = ""; root.forceActiveFocus() }
            backButton: Pill { icon: "back"; implicitHeight: 28; onClicked: settingsPage.back() }
            SettingsGroup {
                title: root.t.volume
                SettingChoice { key: "wheel"; text: root.t.wheel; options: [1, 2, 5].map(n => ({ id: n, name: n + "" })) }
                SettingSwitch { key: "system_sounds"; text: root.t.show_system_sounds }
            }
        }
    }
    focus: true
    Keys.onEscapePressed: if (panel) { panel = ""; forceActiveFocus() } else dismiss()
}
