pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
Item {
    id: root
    property var core: VoiceController.core
    property var media: VoiceController.media
    signal backRequested
    signal expandRequested
    readonly property var sources:(core.mediaCatalog.sources||[]).filter(source=>source.engine==="youtube"||source.engine==="sequence")
    Component.onCompleted:core.refreshMedia()
    ColumnLayout {
        anchors.fill:parent;anchors.margins:8;spacing:10
        RowLayout {
            Layout.fillWidth:true
            TerminalButton { text:"IMAGES";onClicked:root.backRequested() }
            TerminalText { Layout.fillWidth:true;text:"LIVE FEEDS / SATELLITE LOOPS";font.pixelSize:20 }
            IconControl { glyphName:"refresh";Accessible.name:"Refresh live sources";enabled:!root.core.mediaBusy;onClicked:root.core.refreshMedia() }
        }
        RowLayout {
            Layout.fillWidth:true;Layout.fillHeight:true;spacing:12
            Panel {
                Layout.fillWidth:true;Layout.fillHeight:true;padding:8
                ColumnLayout {
                    anchors.fill:parent;spacing:8
                    Item {
                        Layout.fillWidth:true;Layout.fillHeight:true
                        MediaSurface { anchors.fill:parent;media:root.media;core:root.core;visible:["youtube","sequence"].includes(root.media.current.engine) }
                        TerminalText { anchors.centerIn:parent;text:"Select a feed";color:Theme.muted;visible:!["youtube","sequence"].includes(root.media.current.engine) }
                    }
                    RowLayout {
                        Layout.fillWidth:true
                        TerminalText { Layout.fillWidth:true;text:root.media.current.title||"No feed selected";font.pixelSize:23;elide:Text.ElideRight }
                        IconControl { glyphName:"expand";Accessible.name:"Expand observation player";enabled:!!root.media.current.id;onClicked:root.expandRequested() }
                    }
                    TerminalText { Layout.fillWidth:true;text:(root.media.current.classification||"") + (root.media.current.time_label?" / "+root.media.current.time_label:"");color:Theme.muted;font.pixelSize:16;wrapMode:Text.Wrap;visible:text!=="" }
                    TerminalText { Layout.fillWidth:true;text:root.media.current.credits||"";color:Theme.muted;font.pixelSize:15;visible:text!=="" }
                    MediaControls { Layout.fillWidth:true;media:root.media;enabled:!!root.media.current.id }
                }
            }
            ListView {
                id:feeds
                Layout.preferredWidth:root.width<700?140:205
                Layout.fillHeight:true
                model:root.sources;spacing:10;clip:true
                ScrollBar.vertical:ScrollBar{}
                delegate:AbstractButton {
                    id:feed
                    required property var modelData
                    width:feeds.width;height:174
                    enabled:!!modelData.available
                    Accessible.name:modelData.title+". "+modelData.classification+". "+modelData.status
                    onClicked:root.media.play(modelData)
                    background:InstrumentFrame{highlighted:feed.activeFocus||root.media.current.id===feed.modelData.id}
                    contentItem:ColumnLayout {
                        spacing:4
                        ObservationImage {Layout.fillWidth:true;Layout.fillHeight:true;core:root.core;mediaKey:feed.modelData.thumbnail||""}
                        TerminalText {Layout.fillWidth:true;text:feed.modelData.title;font.pixelSize:17;maximumLineCount:2;elide:Text.ElideRight;wrapMode:Text.Wrap}
                        TerminalText {Layout.fillWidth:true;text:feed.modelData.available?feed.modelData.classification:"UNAVAILABLE";color:Theme.muted;font.pixelSize:14;elide:Text.ElideRight}
                    }
                }
            }
        }
        TerminalText {Layout.fillWidth:true;text:root.core.mediaStatus;color:Theme.muted;font.pixelSize:15;maximumLineCount:2;elide:Text.ElideRight;wrapMode:Text.Wrap}
    }
}
