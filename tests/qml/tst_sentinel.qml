import QtQuick
import QtTest
import Astra

TestCase {
    id: test
    name: "SentinelRegression"
    width: 1280; height: 800; visible: true; when: windowShown
    Component { id: shellComponent; Main { visible: true; width: 1280; height: 800 } }

    function cleanup() {
        VoiceController.core.cameraMonitoring = false
        VoiceController.core.monitoredCamera = ""
        VoiceController.core.monitorVolumeCalls = 0
    }

    function test_monitoring_leaves_volume_under_user_control_data() {
        return [0, 25, 50, 75].map(v => ({tag: String(v), volume: v}))
    }

    function test_monitoring_leaves_volume_under_user_control(data) {
        const shell = createTemporaryObject(shellComponent, test)
        verify(shell)
        VoiceController.core.testSystemVolume = data.volume
        VoiceController.core.monitoredCamera = "camera.fixture"
        VoiceController.core.cameraMonitoring = true
        VoiceController.core.cameraSoundDetected("camera.fixture")
        compare(shell.automaticCamera, true)
        compare(VoiceController.core.testSystemVolume, data.volume)
        VoiceController.core.testSystemVolume = 50
        shell.closePreview()
        wait(0)
        compare(VoiceController.core.testSystemVolume, 50)
        VoiceController.core.cameraSoundDetected("camera.fixture")
        compare(VoiceController.core.testSystemVolume, 50)
        shell.closePreview()
        compare(VoiceController.core.monitorVolumeCalls, 0)
    }

    function test_sound_opens_fullscreen_from_ordinary_screen_data() {
        return [{tag: "home", route: "command"}, {tag: "music", route: "audio"}]
    }

    function test_sound_opens_fullscreen_from_ordinary_screen(data) {
        const shell = createTemporaryObject(shellComponent, test)
        verify(shell)
        shell.route(data.route)
        const entity = "camera.fixture"
        VoiceController.core.monitoredCamera = entity
        VoiceController.core.cameraMonitoring = true
        const overlay = findChild(shell, "visualResponseOverlay")
        overlay.show({type: "summary", title: "Fixture", content: {summary: "Fixture"}})
        VoiceController.core.cameraSoundDetected(entity)
        compare(shell.previewKind, "camera")
        compare(shell.liveCameraEntity, entity)
        compare(shell.automaticCamera, true)
        tryCompare(overlay, "visible", false)
        VoiceController.core.cameraMonitoring = false
        tryCompare(shell, "automaticCamera", false)
        compare(shell.previewKind, "")
        VoiceController.core.cameraMonitoring = true
        VoiceController.core.cameraSoundDetected(entity)
        compare(shell.automaticCamera, true)
        shell.closePreview()
        compare(shell.sectionKey, data.route)
    }

    function test_shell_starts_with_agenda_and_monitoring_covers_visual_response() {
        const shell = createTemporaryObject(shellComponent, test)
        verify(shell, "The full application must load, including the AGENDA component")
        shell.route("agenda")
        compare(shell.sectionKey, "agenda")
        const overlay = findChild(shell, "visualResponseOverlay")
        const preview = findChild(shell, "fullscreenPreview")
        verify(overlay); verify(preview)
        overlay.show({type: "summary", title: "Fixture", content: {summary: "Fixture"}})
        tryCompare(overlay, "visible", true)
        shell.automaticCamera = true
        shell.clockMode = true
        tryCompare(overlay, "visible", false)
        verify(preview.z > overlay.z)
        verify(preview.z > 90, "Monitoring must also cover the inactivity clock")
        shell.automaticCamera = false
        tryCompare(overlay, "visible", true)
        compare(preview.z, 0)
        overlay.dismiss()
    }
}
