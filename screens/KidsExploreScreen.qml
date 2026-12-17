pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import QtCore
import QtMultimedia
import "../astra_core/kids_web/field_guide.js" as Field

Rectangle {
    id: guide
    required property var core
    required property string childName
    signal backRequested()
    radius: 26
    gradient: Gradient {
        GradientStop { position: 0; color: "#173768" }
        GradientStop { position: 1; color: "#081932" }
    }
    property var dataSet: ({})
    property var pending: []
    property int sent: -1
    property string requested: ""
    property string group: ""
    property string uid: ""
    readonly property var entry: dataSet.items?.find(i=>i.id===uid)
    readonly property var rows: !dataSet.items ? [] : group ? Field.fieldRows(dataSet,group) : Field.fieldCategories(dataSet)
    readonly property var scaleRows: Field.fieldScale(dataSet,entry)
    readonly property var spot: Field.fieldSpot(entry)
    readonly property string child: Field.fieldChild(childName)
    Settings { id: prefs; category: "JuniorExplore"; property string snapshot: "" }
    SoundEffect { id: effect; volume: 0.68 }
    function say(text) {
        effect.stop()
        if (dataSet.narration && visible) core.speakKids(text)
    }
    function save() {
        prefs.snapshot = JSON.stringify({data:dataSet, pending:pending})
    }
    function restore() {
        uid = group = ""
        pending = []
        dataSet = ({})
        try {
            const cache = JSON.parse(prefs.snapshot)
            if (cache.data.child === child) {
                pending = cache.pending
                if (cache.data.expires > Date.now() && !core.connected) dataSet = cache.data
            }
        } catch (_) {}
        sync()
    }
    function sync() {
        if (!visible || !core.connected || sent >= 0) return
        sent = pending.length
        core.exploreKids(sent ? {child:child,events:pending} : {})
    }
    function update(event) {
        const next = Object.assign({},dataSet)
        Field.fieldEvent(next,event)
        dataSet = next
        pending = pending.concat([event]).slice(-64)
        save()
        flush.restart()
    }
    function openItem(item, jump) {
        if (!item) return
        if (jump || !group) group = item.category
        uid = item.id
        say(item.name + ". " + item.fact)
        update({op:"visit",id:item.id})
    }
    function step(delta) {
        if (!rows.length) return
        const i = rows.findIndex(r=>r.id===uid)
        openItem(rows[(i+rows.length+delta)%rows.length],false)
    }
    function back() {
        core.stopKidsSpeech()
        if (uid) uid = ""
        else if (group) group = ""
        else backRequested()
    }
    onChildChanged: if (visible && core) restore()
    onVisibleChanged: {
        if (!core) return
        if (visible) restore()
        else { core.stopKidsSpeech(); effect.stop(); uid = group = requested = ""; dataSet = ({}) }
    }
    Timer { id: flush; interval: 450; onTriggered: guide.sync() }
    Timer {
        interval: 30000; running: guide.visible; repeat: true
        onTriggered: {
            if (guide.dataSet.expires <= Date.now()) { guide.backRequested(); return }
            guide.sync()
        }
    }
    Connections {
        target: guide.core
        function onConnectionChanged() { if (guide.core.connected) guide.sync() }
        function onExploreReady(data) {
            const count = guide.sent
            guide.sent = -1
            if (!guide.visible || count < 0) return
            if (data.child !== guide.child) {
                if (guide.core.connected) { prefs.snapshot = ""; guide.backRequested() }
                return
            }
            guide.pending = guide.pending.slice(count)
            guide.pending.forEach(e=>Field.fieldEvent(data,e))
            guide.dataSet = data
            if (guide.uid && !guide.entry) { guide.core.stopKidsSpeech(); guide.uid = guide.group = "" }
            guide.save()
            if (guide.requested) {
                const item = data.items.find(i=>i.id===guide.requested)
                guide.requested = ""
                guide.openItem(item,true)
            }
            if (guide.pending.length) flush.restart()
        }
    }
    component Key: Button {
        id: key
        property color tint: "#285287"
        implicitHeight: 56
        implicitWidth: Math.max(60, label.implicitWidth+24)
        background: Rectangle { radius: 20; color: key.down ? "#2DBFAF" : key.tint; border.color: "#608ECD"; border.width: 2 }
        contentItem: Text {
            id: label
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            text: key.text; color: "white"; font.pixelSize: 24; font.bold: true
        }
    }
    component Picture: Item {
        id: picture
        required property var subject
        clip: true
        Image {
            width: 4.08*Math.max(picture.width,picture.height); height: width
            x: (picture.width-width/4)/2 - width/4*((picture.subject?.tile||0)%4)
            y: (picture.height-height/4)/2 - height/4*Math.floor((picture.subject?.tile||0)/4)
            source: picture.subject ? "../astra_core/kids_web/field"+picture.subject.plate+".jpg" : ""
            sourceSize.width: picture.width > 270 ? 1440 : 640
            asynchronous: true
        }
    }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 12; spacing: 10
        RowLayout {
            Layout.fillWidth: true
            Key { text:"‹"; Accessible.name:"Back"; onClicked:guide.back() }
            Text {
                Layout.fillWidth: true; color:"white"; font.bold:true; font.pixelSize:25; elide:Text.ElideRight
                text: guide.entry?.name || guide.dataSet.categories?.find(c=>c.id===guide.group)?.name ||
                      (guide.group==="stars"?"Favorites":guide.group==="recent"?"Recent":"Explore")
                TapHandler { onTapped: guide.say(parent.text) }
            }
            Key { text:"☀"; Accessible.name:"Today's discovery"; enabled:!!guide.rows.length||!!guide.dataSet.items?.length
                onClicked:guide.openItem(Field.fieldPick(guide.dataSet,true),true) }
            Key { text:"🎲"; Accessible.name:"Surprise me"; enabled:!!guide.dataSet.items?.length
                onClicked:guide.openItem(Field.fieldPick(guide.dataSet,false,guide.uid),true) }
            Key { text:"★"; tint:"#9B5A13"; Accessible.name:"Favorites"
                onClicked:{guide.uid="";guide.group="stars";guide.say("Your favorites")} }
            Key { text:"◷"; Accessible.name:"Recent"; onClicked:{guide.uid="";guide.group="recent";guide.say("Your recent discoveries")} }
        }
        GridView {
            id: grid
            visible: !guide.entry
            Layout.fillWidth:true; Layout.fillHeight:true; clip:true
            cellWidth: width/Math.max(2,Math.floor(width/195)); cellHeight: Math.min(204,cellWidth*.88)
            model: visible ? guide.rows : []
            Text {
                anchors.centerIn:parent; color:"white"; font.pixelSize:22
                visible: !grid.count
                text: guide.sent>=0 ? "Loading…" : guide.group ? "Explore to fill this page!" : "Connect to ASTRA to start"
            }
            delegate: Item {
                id: card
                required property var modelData
                width:grid.cellWidth; height:grid.cellHeight
                Rectangle {
                    anchors.fill:parent; anchors.margins:5; radius:16; color:"#1C426C"; border.color:"#578EB8"
                    Picture { anchors.fill:parent; anchors.margins:5; subject:card.modelData }
                    Rectangle {
                        anchors.bottom:parent.bottom; width:parent.width; height:48; color:"#DD0B2040"; radius:12
                        Text { anchors.fill:parent; anchors.margins:4; color:"white"; font.pixelSize:17; font.bold:true
                            text:card.modelData.name; wrapMode:Text.WordWrap; horizontalAlignment:Text.AlignHCenter; verticalAlignment:Text.AlignVCenter }
                    }
                    scale: touch.pressed ? .96 : 1
                    TapHandler {
                        id:touch
                        onTapped: {
                            if (guide.group) guide.openItem(card.modelData,false)
                            else { guide.say(card.modelData.name); guide.group=card.modelData.id }
                        }
                        onLongPressed: guide.say(card.modelData.name)
                    }
                }
            }
        }
        RowLayout {
            visible: !!guide.entry; spacing:14; Layout.fillWidth:true; Layout.fillHeight:true
            Item {
                Layout.fillWidth:true; Layout.fillHeight:true; Layout.preferredWidth:guide.width*.49
                Picture {
                    id:hero
                    anchors.centerIn:parent; width:Math.min(parent.width,parent.height);height:width
                    subject:guide.entry
                    TapHandler { onTapped: if (guide.entry) guide.say(guide.entry.name) }
                    Key {
                        visible:!!guide.spot; text:"+"; tint:"#BC6420"
                        x:(guide.spot?.[0]||50)*hero.width/100-width/2
                        y:(guide.spot?.[1]||50)*hero.height/100-height/2
                        onClicked:guide.say(guide.spot[2])
                    }
                }
                DragHandler {
                    target:null; yAxis.enabled:false
                    onActiveChanged: if (!active && Math.abs(translation.x)>48) guide.step(translation.x<0?1:-1)
                }
            }
            ColumnLayout {
                Layout.fillWidth:true; Layout.preferredWidth:guide.width*.46; Layout.fillHeight:true
                RowLayout {
                    Key { text:"🔊"; tint:"#147D77"; onClicked:guide.say(guide.entry.name+". "+guide.entry.fact) }
                    Key {
                        readonly property bool liked: !!guide.dataSet.favorites?.includes(guide.uid)
                        text:liked?"★":"☆"; tint:liked?"#95570B":"#285287"
                        onClicked: { guide.update({op:"star",id:guide.uid,on:!liked}); if(guide.group==="stars" && !liked) guide.uid="" }
                    }
                    Key { text:"♫"; visible:guide.dataSet.sound===true && !!Field.fieldSound(guide.entry)
                        onClicked: { guide.core.stopKidsSpeech(); effect.source="../astra_core/kids_web/field"+Field.fieldSound(guide.entry)+".wav";effect.play() } }
                    Item { Layout.fillWidth:true }
                    Key { text:"‹"; onClicked:guide.step(-1) }
                    Key { text:"›"; onClicked:guide.step(1) }
                }
                Flickable {
                    Layout.fillWidth:true; Layout.fillHeight:true; clip:true; contentHeight:fact.height
                    onContentHeightChanged: contentY=0
                    Text {
                        id:fact; width:parent.width; wrapMode:Text.WordWrap; textFormat:Text.PlainText
                        color:"white"; font.pixelSize:Math.max(18,Math.min(25,guide.height*.046)); text:guide.entry?.fact||""
                    }
                }
                Repeater {
                    model:guide.scaleRows
                    delegate: Rectangle {
                        id:bar
                        required property var modelData
                        Layout.fillWidth:true; height:34; radius:9; color:"#18365B"
                        Rectangle { height:34; radius:9; color:"#167673"; width:Math.max(3,bar.width*bar.modelData.value/Math.max(...guide.scaleRows.map(i=>i.value))) }
                        Text { anchors.centerIn:parent; color:"white"; font.pixelSize:16; font.bold:true; text:bar.modelData.name+"  ≈ "+bar.modelData.value+" "+bar.modelData.unit }
                        TapHandler { onTapped:guide.say(Field.fieldSize(bar.modelData)) }
                    }
                }
                RowLayout {
                    Repeater {
                        model:guide.entry?Field.fieldRelated(guide.dataSet,guide.entry):[]
                        delegate: Picture {
                            id:more
                            required property var modelData
                            subject:modelData; Layout.preferredWidth:104; Layout.preferredHeight:76
                            TapHandler { onTapped:guide.openItem(more.modelData,true) }
                        }
                    }
                    Text { text:"↗"; color:"#80EFE7"; font.pixelSize:32 }
                }
            }
        }
    }
}
