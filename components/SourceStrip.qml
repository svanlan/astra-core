pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import Astra
ListView {
    id: strip
    required property var core
    required property var media
    property var sources: []
    signal playRequested
    model:sources
    orientation:ListView.Horizontal;spacing:12;clip:true;implicitHeight:116
    ScrollBar.horizontal:ScrollBar{}
    delegate:Item {
        id:source
        required property var modelData
        width:265;height:strip.height-12
        InstrumentFrame{anchors.fill:parent}
        AbstractButton {
            id:play
            anchors.fill:parent;anchors.margins:10;anchors.rightMargin:48
            objectName:"mediaSourcePlay_"+source.modelData.id
            enabled:!!(source.modelData.available||source.modelData.stream_url)&&source.modelData.engine!=="pending"
            Accessible.name:(source.modelData.available?"Play ":source.modelData.stream_url?"Try published stream ":"Unavailable ")+source.modelData.title
            onClicked:{strip.media.play(source.modelData);strip.playRequested()}
            background:Rectangle{visible:play.visualFocus;color:"transparent";border.color:Theme.cyan;radius:5}
            contentItem:ColumnLayout {
                spacing:5
                RowLayout {
                    Layout.fillWidth:true
                    ObservationImage{Layout.preferredWidth:52;Layout.preferredHeight:50;core:strip.core;mediaKey:source.modelData.thumbnail||"";visible:!!mediaKey}
                    TerminalText{Layout.fillWidth:true;text:source.modelData.title;wrapMode:Text.Wrap;maximumLineCount:2;elide:Text.ElideRight;font.pixelSize:19}
                }
                TerminalText{Layout.fillWidth:true;text:source.modelData.available?source.modelData.classification:source.modelData.stream_url?"TRY PUBLISHED STREAM":"UNAVAILABLE";color:source.modelData.available?Theme.muted:Theme.warning;font.pixelSize:14;elide:Text.ElideRight}
            }
        }
        IconControl {
            anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter
            glyphName:"info";Accessible.name:"Open provider information for "+source.modelData.title
            enabled:!!source.modelData.provider_url
            onClicked:{const url=source.modelData.provider_url||"";if(url.startsWith("https://"))Qt.openUrlExternally(url)}
        }
    }
}
