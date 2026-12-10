pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
Item {
    id: screen
    property var core: VoiceController.core
    property int tab: 0
    property date now: new Date()
    property real elapsed: ClockPreferences.elapsed()
    property string editingAlarm: ""
    property var selectedDays: []
    readonly property var alarms: core.clockState.alarms || []
    readonly property real serverNow: now.getTime()/1000 + (core.clockState.client_offset || 0)
    Component.onCompleted: core.refreshClock()
    Timer { interval: screen.tab===3 && ClockPreferences.stopwatchRunning ? 50 : 1000; repeat: true; running: screen.visible; onTriggered: {screen.now=new Date();screen.elapsed=ClockPreferences.elapsed()} }
    function edit(alarm) { editingAlarm=alarm?.id||"";alarmName.text=alarm?.label||"Alarm";hours.value=alarm?.hour??7;minutes.value=alarm?.minute??0;selectedDays=alarm?.days||[];alarmEnabled.checked=alarm?.enabled??true;tab=2 }
    Rectangle { anchors.fill:parent; color:"#071014"; radius:13 }
    InstrumentFrame { anchors.fill:parent; fill:"#071014"; edge:"#344D5A" }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 12; spacing: 12
        RowLayout {
            Layout.fillWidth: true
            Repeater { model: ["Clock","Timers","Alarms","Stopwatch"]; delegate: TerminalButton {
                required property string modelData;required property int index
                text:modelData;selected:screen.tab===index;Layout.fillWidth:true;onClicked:screen.tab=index
            } }
        }
        TerminalText { Layout.fillWidth:true; text:screen.core.clockStatus;visible:text!=="";wrapMode:Text.Wrap;color:Theme.warning }
        ScrollView {
            id:clockScroll
            Layout.fillWidth:true;Layout.fillHeight:true;contentWidth:availableWidth;clip:true
            ColumnLayout {
                width:clockScroll.availableWidth;spacing:14
                ColumnLayout {
                    visible:screen.tab===0;Layout.fillWidth:true
                    TerminalText { Layout.fillWidth:true;objectName:"clockDigits";horizontalAlignment:Text.AlignHCenter;font.family:Theme.display;font.pixelSize:Math.min(130,screen.width/8);text:Qt.formatTime(screen.now,ClockPreferences.clock24h?"HH:mm:ss":"h:mm:ss AP") }
                    TerminalText { Layout.fillWidth:true;horizontalAlignment:Text.AlignHCenter;font.pixelSize:24;text:Qt.formatDate(screen.now,"dddd, MMMM d, yyyy") }
                    ToggleRow { Layout.fillWidth:true;text:"24-hour time";checked:ClockPreferences.clock24h;onToggled:ClockPreferences.clock24h=checked }
                    TerminalText { Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.muted;text:screen.core.clockBackgroundStatus() }
                }
                ColumnLayout {
                    visible:screen.tab===1;Layout.fillWidth:true
                    TerminalField { id:timerName;Layout.fillWidth:true;placeholderText:"Timer name";text:"Timer";Accessible.name:"Timer name" }
                    RowLayout {
                        TerminalText {text:"Hours"}
SpinBox {id:timerHours;from:0;to:23;editable:true;Accessible.name:"Timer hours"}
                        TerminalText {text:"Minutes"}
SpinBox {id:timerMinutes;from:0;to:59;value:5;editable:true;Accessible.name:"Timer minutes"}
                        TerminalText {text:"Seconds"}
SpinBox {id:timerSeconds;from:0;to:59;editable:true;Accessible.name:"Timer seconds"}
                    }
                    Flow {
                        Layout.fillWidth:true;spacing:8
                        Repeater {model:[1,5,10,25];delegate:TerminalButton {required property int modelData;text:modelData+" min";onClicked:{timerHours.value=0;timerMinutes.value=modelData;timerSeconds.value=0}}}
                        TerminalButton {text:"Start timer";enabled:screen.core.connected&&!screen.core.clockBusy&&(timerHours.value*3600+timerMinutes.value*60+timerSeconds.value)>0;onClicked:screen.core.clockCommand("timer_create",{label:timerName.text.trim()||"Timer",seconds:timerHours.value*3600+timerMinutes.value*60+timerSeconds.value})}
                    }
                    Repeater {
                        model:screen.core.timers||[]
                        delegate:Panel {
                            required property var modelData
                            Layout.fillWidth:true;implicitHeight:timerRow.implicitHeight+28
                            ColumnLayout {
                                id:timerRow;anchors.fill:parent
                                TerminalText {Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:24;text:modelData.label+" · "+(modelData.state==="due"?"Complete":ClockPreferences.duration(modelData.state==="paused"?modelData.remaining:modelData.due-screen.serverNow))+(modelData.state==="paused"?" · Paused":"")}
                                Flow {
                                    Layout.fillWidth:true;spacing:8
                                    TerminalButton {text:modelData.state==="paused"?"Resume":"Pause";enabled:!screen.core.clockBusy&&modelData.state!=="due";onClicked:screen.core.clockCommand(modelData.state==="paused"?"timer_resume":"timer_pause",{id:modelData.id})}
                                    TerminalButton {text:"+1 minute";enabled:!screen.core.clockBusy;onClicked:screen.core.clockCommand("timer_add",{id:modelData.id,seconds:60})}
                                    TerminalButton {text:modelData.state==="due"?"Dismiss":"Cancel";enabled:!screen.core.clockBusy;onClicked:screen.core.clockCommand(modelData.state==="due"?"timer_ack":"timer_cancel",{id:modelData.id})}
                                }
                            }
                        }
                    }
                    TerminalText {Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.muted;text:"Named timers are shared through RELAY when terminal permissions allow. Use existing timer voice commands to create, pause, resume or add time."}
                }
                ColumnLayout {
                    visible:screen.tab===2;Layout.fillWidth:true
                    TerminalText {text:screen.editingAlarm?"Edit alarm":"New alarm";font.pixelSize:22}
                    TerminalField {id:alarmName;Layout.fillWidth:true;text:"Alarm";Accessible.name:"Alarm name"}
                    RowLayout {
                        TerminalText {text:"Hour (0–23)"}
SpinBox {id:hours;from:0;to:23;value:7;editable:true;Accessible.name:"Alarm hour"}
                        TerminalText {text:"Minute"}
SpinBox {id:minutes;from:0;to:59;editable:true;Accessible.name:"Alarm minute"}
                        CheckBox {id:alarmEnabled;text:"Enabled";checked:true;Accessible.name:"Alarm enabled"}
                    }
                    Flow {
                        Layout.fillWidth:true;spacing:6
                        Repeater {model:["Mon","Tue","Wed","Thu","Fri","Sat","Sun"];delegate:CheckBox {
                            required property string modelData;required property int index
                            text:modelData;checked:screen.selectedDays.includes(index);Accessible.name:"Repeat on "+modelData
                            onClicked:screen.selectedDays=checked?screen.selectedDays.concat([index]):screen.selectedDays.filter(d=>d!==index)
                        }}
                    }
                    TerminalText {text:"No repeat days: one-shot alarm. Time zone: "+(screen.core.clockState.timezone||"Core household time zone");Layout.fillWidth:true;wrapMode:Text.Wrap;color:Theme.muted}
                    RowLayout {
                        TerminalButton {text:screen.editingAlarm?"Save alarm":"Create alarm";enabled:screen.core.connected&&!screen.core.clockBusy;onClicked:{screen.core.clockCommand("alarm_save",{id:screen.editingAlarm,label:alarmName.text.trim()||"Alarm",hour:hours.value,minute:minutes.value,days:screen.selectedDays,enabled:alarmEnabled.checked});screen.editingAlarm=""}}
                        TerminalButton {text:"New alarm";onClicked:screen.edit(null)}
                    }
                    Repeater {
                        model:screen.alarms
                        delegate:Panel {
                            required property var modelData
                            Layout.fillWidth:true;implicitHeight:alarmRow.implicitHeight+28
                            ColumnLayout {
                                id:alarmRow;anchors.fill:parent
                                TerminalText {Layout.fillWidth:true;wrapMode:Text.Wrap;font.pixelSize:23;text:modelData.label+" · "+modelData.hour.toString().padStart(2,"0")+":"+modelData.minute.toString().padStart(2,"0")+(modelData.due_event?" · Due":modelData.snooze_until?" · Snoozing":modelData.enabled?" · Enabled":" · Disabled")}
                                TerminalText {text:modelData.days.length?modelData.days.map(d=>["Mon","Tue","Wed","Thu","Fri","Sat","Sun"][d]).join(" · "):"One shot";color:Theme.muted}
                                Flow {
                                    Layout.fillWidth:true;spacing:8
                                    TerminalButton {text:"Edit";onClicked:screen.edit(modelData)}
                                    TerminalButton {text:modelData.enabled?"Disable":"Enable";enabled:!screen.core.clockBusy;onClicked:screen.core.clockCommand("alarm_save",{id:modelData.id,label:modelData.label,hour:modelData.hour,minute:modelData.minute,days:modelData.days,enabled:!modelData.enabled})}
                                    TerminalButton {text:"Snooze "+ClockPreferences.snoozeMinutes+" min";visible:!!modelData.due_event;enabled:!screen.core.clockBusy;onClicked:screen.core.clockCommand("alarm_snooze",{id:modelData.id,occurrence:modelData.due_event,seconds:ClockPreferences.snoozeMinutes*60})}
                                    TerminalButton {text:"Dismiss";visible:!!modelData.due_event;enabled:!screen.core.clockBusy;onClicked:screen.core.clockCommand("alarm_dismiss",{id:modelData.id,occurrence:modelData.due_event})}
                                    TerminalButton {text:"Delete";enabled:!screen.core.clockBusy;onClicked:screen.core.clockCommand("alarm_delete",{id:modelData.id})}
                                }
                            }
                        }
                    }
                }
                ColumnLayout {
                    visible:screen.tab===3;Layout.fillWidth:true
                    TerminalText {Layout.fillWidth:true;horizontalAlignment:Text.AlignHCenter;font.family:Theme.display;font.pixelSize:Math.min(90,screen.width/10);text:ClockPreferences.duration(Math.floor(screen.elapsed/1000))+"."+Math.floor(screen.elapsed%1000/10).toString().padStart(2,"0")}
                    RowLayout {
                        TerminalButton {text:ClockPreferences.stopwatchRunning?"Pause":ClockPreferences.stopwatchBase?"Resume":"Start";onClicked:{ClockPreferences.stopwatchRunning?ClockPreferences.pauseStopwatch():ClockPreferences.startStopwatch();screen.elapsed=ClockPreferences.elapsed()}}
                        TerminalButton {text:"Lap";enabled:ClockPreferences.stopwatchRunning;onClicked:ClockPreferences.lap()}
                        TerminalButton {text:"Reset";onClicked:{ClockPreferences.resetStopwatch();screen.elapsed=0}}
                    }
                    Repeater {model:JSON.parse(ClockPreferences.lapsJson);delegate:TerminalText {required property real modelData;required property int index;text:"Lap "+(index+1)+" · "+ClockPreferences.duration(Math.floor(modelData/1000))+"."+Math.floor(modelData%1000/10).toString().padStart(2,"0")}}
                }
            }
        }
    }
}
