import QtQuick
import QtTest
import Astra

TestCase {
    id: tests
    name: "NativeObservatory"
    width: 1280
    height: 800
    when: windowShown
    visible: true
    property var screen
    property var viewer
    readonly property var earth: ({id: "earth-test", source: "epic", source_name: "Test EPIC", category: "Earth",
        title: "Synthetic Earth observation", target: "Earth", description: "Test caption", kind: "Delayed satellite observation",
        credits: "Test image fixture", time_label: "Observed UTC: 2026-11-18T10:00:00Z", thumbnail: "a".repeat(64),
        full: "b".repeat(64), provider_url: "https://epic.gsfc.nasa.gov/", frames: [
            {media: "c".repeat(64), observed_at: "2026-11-18T10:00:00Z"},
            {media: "d".repeat(64), observed_at: "2026-11-18T11:00:00Z"}]})
    readonly property var space: ({id: "space-test", source: "webb", source_name: "Test Webb", category: "Space",
        title: "Synthetic nebula release", target: "Test nebula", description: "Test caption", kind: "Archived telescope release",
        credits: "Test image fixture", time_label: "Released UTC: 2026-11-18; observation time not supplied", thumbnail: "e".repeat(64),
        full: "f".repeat(64), provider_url: "https://esawebb.org/", frames: []})
    QtObject {
        id: mock
        property var observatory: ({items: [tests.earth, tests.space], sources: [
            {id: "epic", name: "Test EPIC", category: "Earth", status: "available"},
            {id: "webb", name: "Test Webb", category: "Space", status: "available"}]})
        property var observationFavorites: []
        property bool observatoryBusy: false
        property string observatoryStatus: "Synthetic fixture / no real provider call"
        property bool watching: false
        signal observationImageReady(string key, string localUrl, string error)
        function observationImage(key) { return "" }
        function watchObservatory(active) { watching = active }
        function refreshObservatory() {}
        function favoriteObservation(item) { observationFavorites = observationFavorites.length ? [] : [item] }
    }
    Component { id: mediaComponent; MediaScreen { width: 1280; height: 800 } }
    Component { id: viewerComponent; ObservationViewer { width: 1280; height: 800 } }
    SignalSpy { id: openSpy; signalName: "observationRequested" }
    SignalSpy { id: closeSpy; signalName: "closed" }
    function init() {
        mock.observationFavorites = []
        screen = createTemporaryObject(mediaComponent, tests, {core: mock})
        verify(screen)
        verify(waitForRendering(screen))
        openSpy.target = screen
        openSpy.clear()
    }
    function cleanup() {
        openSpy.target = null
        closeSpy.target = null
        viewer = null
        screen = null
    }
    function test_categories_and_open() {
        const grid = findChild(screen, "observationGallery")
        compare(grid.count, 2)
        const category = findChild(screen, "observationCategory")
        category.currentIndex = 1
        tryCompare(grid, "count", 1)
        compare(screen.visibleItems[0].category, "Earth")
        category.currentIndex = 2
        tryCompare(grid, "count", 1)
        compare(screen.visibleItems[0].category, "Space")
        category.currentIndex = 0
        tryCompare(grid, "count", 2)
        const source = findChild(screen, "observationSource")
        source.currentIndex = 2
        tryCompare(grid, "count", 1)
        compare(screen.visibleItems[0].source, "webb")
        source.currentIndex = 0
        tryCompare(grid, "count", 2)
        const card = findChild(grid, "observationCard0")
        verify(card)
        mouseClick(card)
        compare(openSpy.count, 1)
        compare(openSpy.signalArguments[0][0].id, tests.earth.id)
        category.currentIndex = 3
        tryCompare(grid, "count", 0)
        mock.favoriteObservation(tests.earth)
        tryCompare(grid, "count", 1)
    }
    function test_viewer_zoom_sequence_favorite_close() {
        screen.visible = false
        viewer = createTemporaryObject(viewerComponent, tests, {core: mock, observation: tests.earth})
        verify(viewer)
        verify(waitForRendering(viewer))
        closeSpy.target = viewer
        closeSpy.clear()
        compare(viewer.zoom, 1)
        mouseClick(findChild(viewer, "observationZoomIn"))
        verify(viewer.zoom > 1)
        viewer.setZoom(100)
        compare(viewer.zoom, 4)
        viewer.setZoom(-1)
        compare(viewer.zoom, 1)
        mouseClick(findChild(viewer, "observationNext"))
        compare(viewer.frameIndex, 1)
        compare(viewer.mediaKey, tests.earth.frames[1].media)
        mouseClick(findChild(viewer, "observationFavorite"))
        tryCompare(viewer, "isFavorite", true)
        mouseClick(findChild(viewer, "observationClose"))
        compare(closeSpy.count, 1)
    }
    function test_image_failure_feedback() {
        const card = findChild(screen, "observationGallery")
        verify(card)
        const picture = findChild(screen, "observationThumbnail0")
        verify(picture)
        mock.observationImageReady(tests.earth.thumbnail, "", "Offline / no cached image")
        tryCompare(picture, "imageState", "error")
        compare(picture.errorText, "Offline / no cached image")
        picture.request(true)
        compare(picture.errorText, "")
        // An observation remains selectable even when its image cannot load.
        compare(screen.visibleItems.length, 2)
        compare(screen.visibleItems[0].title, tests.earth.title)
    }
}
