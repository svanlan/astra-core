import QtQuick
QtObject {
    property bool adultEnabled: false
    readonly property var groups: [
        {key:"command",label:"Command",icon:"home",routes:["command"]},
        {key:"home",label:"Home",icon:"light",routes:["lighting"]},
        {key:"security",label:"Security",icon:"camera",routes:["cameras"]},
        {key:"intelligence",label:"Intelligence",icon:"voice",routes:["voice"]},
        {key:"entertainment",label:"Entertainment",icon:"media",routes:["cinema"]},
        {key:"audio",label:"Music",icon:"audio",routes:["audio"]},
        {key:"agenda",label:"Agenda",icon:"orbit",routes:["agenda"]},
        {key:"clock",label:"Clock",icon:"clock",routes:["clock"]},
        {key:"downloads",label:"Downloads",icon:"queue",routes:["downloads"]}
    ].concat(adultEnabled ? [{key:"adult",label:"Adult",icon:"media",routes:["adult"]}] : [])
     .concat([
        {key:"observatory",label:"Observatory",icon:"orbit",routes:["media"]}
    ])
    readonly property var group: groups.find(category => category.routes.includes(key))
    readonly property int groupIndex: groups.indexOf(group)
    readonly property var secondary: (group?.routes || []).map(route => sections.find(section => section.key === route))
    function openGroup(index) {
        const destination = groups[index]?.routes[0]
        return destination ? openKey(destination) : false
    }
    property var sections: [
        {key:"command",label:"Command",icon:"home"},
        {key:"voice",label:"Assistant",icon:"voice"},
        {key:"media",label:"Observatory",icon:"orbit"},
        {key:"audio",label:"Audio",icon:"audio"},
        {key:"cinema",label:"Cinema",icon:"media"},
        {key:"downloads",label:"Downloads",icon:"queue"},
        {key:"lighting",label:"Lighting",icon:"light"},
        {key:"cameras",label:"Cameras",icon:"camera"},
        {key:"devices",label:"Terminals",icon:"devices"},
        {key:"settings",label:"Settings",icon:"settings"},
        {key:"adult",label:"Adult",icon:"media"},
        {key:"agenda",label:"Agenda",icon:"orbit"},
        {key:"clock",label:"Clock",icon:"clock"}
    ]
    property int currentIndex: 0
    property var history: []
    readonly property string key: sections[currentIndex].key
    onAdultEnabledChanged: if (!adultEnabled) {
        history = history.filter(index => sections[index].key !== "adult")
        if (key === "adult") currentIndex = 0
    }
    function open(index) {
        if (index < 0 || index >= sections.length || index === currentIndex ||
                (sections[index].key === "adult" && !adultEnabled)) return false
        history = history.concat([currentIndex]).slice(-32)
        currentIndex = index
        return true
    }
    function openKey(key) {
        for (let i=0;i<sections.length;i++) if (sections[i].key === key) return open(i)
        return false
    }
    function back() {
        if (!history.length) { currentIndex=0; return }
        currentIndex=history[history.length-1]
        history=history.slice(0,-1)
    }
}
