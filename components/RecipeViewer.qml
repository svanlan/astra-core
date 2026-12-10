import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import Astra

Rectangle {
    id: recipeRoot
    property var recipe: ({})
    property real scaleFactor: 1.0
    property int currentStep: 0
    property var checkedMap: ({})
    signal closeRequested()
    signal timerRequested(int minutes, string label)

    color: "#09101B"
    radius: 20
    border.color: Qt.rgba(Theme.cyan.r, Theme.cyan.g, Theme.cyan.b, 0.32)
    border.width: 1

    readonly property var ingredients: recipe?.ingredients || []
    readonly property var steps: recipe?.steps || []
    readonly property int baseServings: recipe?.servings || 4

    function nextStep() {
        if (steps.length > 0 && currentStep < steps.length - 1) currentStep += 1
    }
    function prevStep() {
        if (currentStep > 0) currentStep -= 1
    }
    function setScale(factor) {
        scaleFactor = Math.max(0.25, Math.min(8.0, Number(factor) || 1.0))
    }
    function formatIngredient(item) {
        if (!item) return ""
        if (item.quantity === null || item.quantity === undefined || scaleFactor === 1.0)
            return item.text || ""
        const scaled = Math.round(Number(item.quantity) * scaleFactor * 100) / 100
        return scaled + " " + (item.rest || "")
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                TerminalText {
                    text: recipe?.title || "Recipe"
                    font.family: Theme.display
                    font.pixelSize: 28
                    color: Theme.cyan
                }
                TerminalText {
                    text: (recipe?.provenance === "saved_personal" ? "SAVED PERSONAL RECIPE" : "RECIPE")
                        + " · Serves " + Math.round(baseServings * scaleFactor)
                        + (recipe?.prep_time ? " · Prep " + recipe.prep_time : "")
                        + (recipe?.cook_time ? " · Cook " + recipe.cook_time : "")
                    font.pixelSize: 14
                    color: Theme.muted
                }
            }
            TerminalButton { text: "0.5×"; selected: scaleFactor === 0.5; onClicked: setScale(0.5) }
            TerminalButton { text: "1×"; selected: scaleFactor === 1.0; onClicked: setScale(1.0) }
            TerminalButton { text: "2×"; selected: scaleFactor === 2.0; onClicked: setScale(2.0) }
            TerminalButton { text: "Close"; onClicked: recipeRoot.closeRequested() }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 14

            // Left: Interactive Ingredient Checklist
            Rectangle {
                Layout.preferredWidth: parent.width * 0.42
                Layout.fillHeight: true
                color: Theme.panel
                radius: 8
                border.color: Theme.border
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 8
                    TerminalText {
                        text: "INGREDIENTS (" + ingredients.length + ")"
                        font.family: Theme.display
                        font.pixelSize: 16
                        color: Theme.accent
                    }
                    ListView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 6
                        model: ingredients
                        delegate: Rectangle {
                            required property var modelData
                            required property int index
                            width: ListView.view.width
                            height: Math.max(42, ingTxt.implicitHeight + 16)
                            radius: 6
                            color: recipeRoot.checkedMap[index] ? Theme.rail : Theme.surface
                            border.color: recipeRoot.checkedMap[index] ? Theme.cyan : Theme.border
                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 8
                                spacing: 8
                                TerminalText {
                                    text: recipeRoot.checkedMap[index] ? "☑" : "☐"
                                    font.pixelSize: 18
                                    color: recipeRoot.checkedMap[index] ? Theme.cyan : Theme.muted
                                }
                                TerminalText {
                                    id: ingTxt
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: recipeRoot.formatIngredient(modelData)
                                    opacity: recipeRoot.checkedMap[index] ? 0.55 : 1.0
                                }
                            }
                            MouseArea {
                                anchors.fill: parent
                                onClicked: {
                                    const copy = Object.assign({}, recipeRoot.checkedMap)
                                    copy[index] = !copy[index]
                                    recipeRoot.checkedMap = copy
                                }
                            }
                        }
                    }
                }
            }

            // Right: Step-by-Step Cooking Mode
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: Theme.panel
                radius: 8
                border.color: Theme.border
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 10
                    RowLayout {
                        Layout.fillWidth: true
                        TerminalText {
                            Layout.fillWidth: true
                            text: steps.length ? ("STEP " + (currentStep + 1) + " OF " + steps.length) : "INSTRUCTIONS"
                            font.family: Theme.display
                            font.pixelSize: 18
                            color: Theme.cyan
                        }
                        TerminalButton { text: "◀ Prev"; enabled: currentStep > 0; onClicked: prevStep() }
                        TerminalButton { text: "Next ▶"; enabled: currentStep < steps.length - 1; onClicked: nextStep() }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        color: Theme.surface
                        radius: 8
                        border.color: Theme.cyan
                        border.width: 1
                        Flickable {
                            anchors.fill: parent
                            anchors.margins: 16
                            contentHeight: stepText.implicitHeight
                            clip: true
                            TerminalText {
                                id: stepText
                                width: parent.width
                                wrapMode: Text.WordWrap
                                font.pixelSize: 22
                                text: steps.length ? steps[currentStep] : (recipe?.raw_text || "No steps recorded.")
                            }
                        }
                    }
                    TerminalText {
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        font.pixelSize: 13
                        color: Theme.muted
                        text: "Voice cooking mode: say \"Next step\", \"Previous step\", \"Double the recipe\", or \"Set a timer for 20 minutes\"."
                    }
                }
            }
        }
    }
}
