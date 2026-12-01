pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
ScrollView {
    id: screen
    property var core: VoiceController.core
    property var media: VoiceController.media
    property var assistant: VoiceController
    signal navigate(string section)
    signal expandRequested
    signal editRequested
    readonly property bool stacked: width < 720 || AppearanceSettings.largeText
    readonly property string terminalId: core.terminalId || "local"
    readonly property bool needsHome: modules.some(module => ["home", "quickLights"].includes(module.key)
        || (module.key === "observatory" && core.featuredMode === "home"))
    property bool watchingHome: false
    function syncHome() {
        if (watchingHome === needsHome) return
        watchingHome = needsHome
        core.watchHome(watchingHome)
    }
    onNeedsHomeChanged: if (deck.ready) syncHome()
    readonly property real heroHeight: Math.max(300, (height - edit.height - Theme.gap) * 0.66)
    readonly property var modules: DashboardRegistry.ordered(terminalId)
    contentWidth: availableWidth
    contentHeight: deck.height + edit.implicitHeight + Theme.gap + 4
    background: Rectangle { color: Theme.background }
    clip: true
    Component.onCompleted: {
        deck.ready = true
        syncHome()
        refreshVisible()
    }
    function refreshVisible() {
        if (!core.connected) return
        if (needsAudio) core.refreshMedia()
        if (needsObservatory) core.refreshObservatory()
    }
    readonly property bool needsAudio: modules.some(module => module.key === "audio")
    readonly property bool needsObservatory: modules.some(module => module.key === "observatory") && !core.featuredMode
    onNeedsAudioChanged: if (deck.ready && needsAudio && core.connected) core.refreshMedia()
    onNeedsObservatoryChanged: if (deck.ready && needsObservatory && core.connected) core.refreshObservatory()
    Component.onDestruction: { if (watchingHome) core.watchHome(false) }
    Connections {
        target: screen.core
        function onConnectionChanged() { screen.refreshVisible() }
    }
    TerminalButton {
        id: edit
        x: 2; y: 2
        text: "Customize COMMAND"
        glyphName: "settings"
        onClicked: screen.editRequested()
    }
    Item {
        id: deck
        property bool ready: false
        x: 2; y: edit.y + edit.height + Theme.gap
        width: screen.availableWidth-4
        readonly property real gap: 14
        readonly property real hero: screen.heroHeight
        readonly property real bottomHeight: Math.max(140,screen.height-hero-gap-edit.height-Theme.gap-4)
        readonly property real baseHeight: hero+gap+bottomHeight
        function stackedHeight(key) { return (key==="observatory"?340:key==="ai"?230:key==="audio"?240:210)*Theme.textScale }
        readonly property bool featuredFirst: screen.modules[0]?.key === "observatory"
        readonly property real compactFeaturedHeight: featuredFirst ? 340 + gap : 0
        function position(index,key,place) {
            if (!screen.stacked && screen.modules.length < 6) {
                if (featuredFirst && index === 0) return {x:0,y:0,w:width,h:340}
                index -= featuredFirst ? 1 : 0
                const columns = screen.modules.length - (featuredFirst ? 1 : 0) === 1 ? 1 : 2
                const cardWidth = (width - (columns - 1) * gap) / columns
                const cardHeight = 340
                return {x:(index % columns) * (cardWidth + gap), y:compactFeaturedHeight + Math.floor(index / columns) * (340 + gap),
                        w:cardWidth, h:cardHeight}
            }
            if(screen.stacked) {
                let offset=0
                for(let i=0;i<index;i++)offset+=stackedHeight(screen.modules[i].key)+gap
                return {x:0,y:offset,w:width,h:stackedHeight(key)}
            }
            const left=(width-gap)*0.565,right=width-left-gap
            const lower=width-2*gap,c=lower*0.38,home=lower*0.32,system=lower-c-home
            if(place===0)return {x:0,y:0,w:left,h:hero}
            if(place===1)return {x:left+gap,y:0,w:right,h:(hero-gap)/2}
            if(place===2)return {x:left+gap,y:(hero+gap)/2,w:right,h:(hero-gap)/2}
            if(place===3)return {x:0,y:hero+gap,w:c,h:bottomHeight}
            if(place===4)return {x:c+gap,y:hero+gap,w:home,h:bottomHeight}
            if(place===5)return {x:c+home+2*gap,y:hero+gap,w:system,h:bottomHeight}
            return {x:0,y:baseHeight+(place-6)*(220+gap)+gap,w:width,h:220}
        }
        height: !screen.modules.length ? 0 : screen.stacked
            ? screen.modules.reduce((total,module)=>total+stackedHeight(module.key)+gap,0)-gap
            : screen.modules.length < 6 ? compactFeaturedHeight + Math.ceil((screen.modules.length - (featuredFirst ? 1 : 0)) / 2) * (340 + gap) - gap
            : baseHeight+Math.max(0,screen.modules.length-6)*234
        Repeater {
            model: DashboardRegistry.modules
            delegate: Loader {
                id: slot
                objectName: "commandTile_"+modelData.key
                required property var modelData
                readonly property int place: screen.modules.findIndex(module => module.key === modelData.key)
                active: place >= 0
                visible: active
                readonly property var geometry: active ? deck.position(place,modelData.key,place) : ({x:0,y:0,w:0,h:0})
                x:geometry.x;y:geometry.y;width:geometry.w;height:geometry.h
                readonly property url moduleSource: modelData.key !== "observatory" || !screen.core.featuredMode ? Qt.resolvedUrl("../widgets/" + modelData.file + ".qml")
                    : Qt.resolvedUrl(screen.core.featuredMode === "plex" ? "../widgets/CinemaWidget.qml" : "../widgets/FeaturedWidget.qml")
                property bool initialized: false
                function loadModule() {
                    const properties = {core:screen.core, media:screen.media, assistant:screen.assistant, compact:!screen.stacked}
                    if (modelData.file === "CommandShortcutsWidget") properties.kind = modelData.key
                    setSource(moduleSource, properties)
                }
                onModuleSourceChanged: if (initialized) loadModule()
                Component.onCompleted: { initialized = true; loadModule() }
                onLoaded: if (item) {
                    item.compact = Qt.binding(() => !screen.stacked)
                    if (modelData.key === "cinema") item.shortCard = true
                }
                Connections {target:slot.item;function onNavigate(section){screen.navigate(section)}function onExpandRequested(){screen.expandRequested()}}
            }
        }
    }
}
