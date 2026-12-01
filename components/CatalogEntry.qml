import QtQuick

QtObject {
    required property string title
    required property string detail
    required property int duration
    property int resumeAt: 0
    property string kind
    property url artwork
    property color tint
    property string iconName: "media"
}
