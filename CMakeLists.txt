cmake_minimum_required(VERSION 3.19)

project(Astra VERSION 0.9.38 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(Qt6 REQUIRED COMPONENTS Quick QuickControls2 Multimedia Network)

qt_standard_project_setup(REQUIRES 6.10)

# Content of downloaded design from Figma to Qt or similar
if (EXISTS "${CMAKE_CURRENT_LIST_DIR}/importedcontent/CMakeLists.txt")
    add_subdirectory(${CMAKE_CURRENT_LIST_DIR}/importedcontent)
endif()

qt_add_executable(appAstra
    MANUAL_FINALIZATION
    main.cpp
)

set_source_files_properties(theme/Theme.qml theme/MockState.qml theme/DashboardRegistry.qml theme/ClockPreferences.qml
    PROPERTIES QT_QML_SINGLETON_TYPE TRUE)

qt_add_qml_module(appAstra
    URI Astra
    SOURCES
        ui/AppearanceSettings.cpp ui/AppearanceSettings.h
        media/MediaController.cpp media/MediaController.h
        media/EmbeddedVideo.cpp media/EmbeddedVideo.h
        media/EmbeddedYouTube.cpp media/EmbeddedYouTube.h
        voice/CoreClient.cpp voice/CoreClient.h voice/CoreClientObservatory.cpp voice/CoreClientAdult.cpp voice/CoreClientRemote.cpp
        voice/PcmWav.cpp voice/PcmWav.h
        voice/MicrophoneCapture.cpp voice/MicrophoneCapture.h
        voice/RelayClient.cpp voice/RelayClient.h voice/VoiceController.cpp voice/VoiceController.h
        voice/WakeWordEngine.cpp voice/WakeWordEngine.h
        voice/HandsFreeController.cpp voice/HandsFreeController.h
    QML_FILES
        Main.qml
        theme/DashboardRegistry.qml
        components/InstrumentFrame.qml
        components/TerminalField.qml
        components/TerminalDialog.qml
        components/HandsFreeOverlay.qml
        components/CaptureOverlay.qml
        components/RecipeViewer.qml
        components/VisualResponseOverlay.qml
        components/RelayPanel.qml
        components/KidsMessagePopup.qml
        components/CortexPanel.qml
        components/AstraOrb.qml
        components/HorizonCheck.qml
        components/HorizonDock.qml
        components/HorizonProgressBar.qml
        components/HorizonStepper.qml
        components/ActivityStrip.qml
        components/ApplicationsHub.qml
        components/AmbientClock.qml
        screens/ClockScreen.qml
        widgets/ClockWidget.qml
        components/SourceStrip.qml
        components/IconControl.qml
        components/ConsoleHeader.qml
        components/SectionTabs.qml
        components/NavigationState.qml
        components/CommandEditor.qml
        components/GlobalSearch.qml
        components/DashboardWidget.qml
        widgets/AiWidget.qml
        widgets/ObservatoryWidget.qml
        widgets/AudioWidget.qml
        widgets/HomeWidget.qml
        widgets/CinemaWidget.qml
        widgets/FeaturedWidget.qml
        widgets/SystemWidget.qml
        screens/AdultBrowserScreen.qml
        screens/CinemaScreen.qml
        screens/ChannelsGuide.qml
        screens/CinemaLanding.qml
        screens/CinemaDetail.qml
        screens/CinemaPlayback.qml
        theme/MockState.qml
        theme/ClockPreferences.qml
        theme/Theme.qml
        components/SignalSpectrum.qml
        components/MediaControls.qml
        components/MediaSurface.qml
        components/MediaDock.qml
        components/MediaSources.qml
        screens/UnifiedPlayer.qml
        screens/LiveObservatoryScreen.qml
        components/Artwork.qml
        components/CameraFrame.qml
        components/CatalogEntry.qml
        components/LightingBrightness.qml
        components/Glyph.qml
        components/MediaShelf.qml
        components/NavigationRail.qml
        components/OrbitDisplay.qml
        components/Panel.qml
        components/Playback.qml
        components/Scanlines.qml
        components/ScreenPage.qml
        components/StatusTag.qml
        components/TerminalButton.qml
        components/TerminalSelect.qml
        components/TerminalCard.qml
        components/TerminalSlider.qml
        components/TerminalText.qml
        components/ToggleRow.qml
        components/Transport.qml
        components/Waveform.qml
        screens/AudioScreen.qml
        components/MusicArt.qml
        components/CameraSnapshot.qml
        components/LiveCameraView.qml
        screens/CamerasScreen.qml
        screens/DownloadsScreen.qml
        screens/AgendaScreen.qml
        screens/CommandScreen.qml
        widgets/CommandShortcutsWidget.qml
        screens/DevicesScreen.qml
        screens/LightingScreen.qml
        screens/LightControl.qml
        screens/ObservationImage.qml
        screens/ObservationViewer.qml
        screens/MediaScreen.qml
        screens/SettingsScreen.qml
        screens/DisplaySettings.qml
        screens/VoiceScreen.qml
        screens/VoicePreferences.qml
        screens/CoreSettings.qml
        screens/AiSettings.qml
        screens/KidsOrb.qml
        screens/KidsTileIcon.qml
        screens/KidsTapFeedback.qml
        screens/KidsBedtimeScreen.qml
        screens/KidsListenScreen.qml
        screens/KidsWatchScreen.qml
        screens/KidsGamesScreen.qml
        screens/JensenWorld.qml
        screens/RetroArcade.qml
        screens/KidsMonsterStuntGame.qml
        screens/KidsCreateScreen.qml
        screens/KidsLearnScreen.qml
        screens/KidsExploreScreen.qml
        screens/KidsBuildScreen.qml
        screens/KidsHypercar3DStudio.qml
        screens/KidsExtremeBuildStudio.qml
        screens/KidsDiscoverScreen.qml
        screens/KidsChallengesScreen.qml
        screens/KidsModeShell.qml
    RESOURCES
        astra_core/kids_web/field0.jpg
        astra_core/kids_web/field1.jpg
        astra_core/kids_web/field2.jpg
        astra_core/kids_web/field3.jpg
        astra_core/kids_web/field4.jpg
        astra_core/kids_web/field5.jpg
        astra_core/kids_web/field6.jpg
        astra_core/kids_web/field7.jpg
        astra_core/kids_web/field8.jpg
        astra_core/kids_web/field9.jpg
        astra_core/kids_web/field10.jpg
        astra_core/kids_web/field11.jpg
        astra_core/kids_web/field12.jpg
        astra_core/kids_web/field13.jpg
        astra_core/kids_web/field1.wav
        astra_core/kids_web/field2.wav
        astra_core/kids_web/field3.wav
        astra_core/kids_web/field4.wav
        astra_core/kids_web/field5.wav
        astra_core/kids_web/field6.wav
        astra_core/kids_web/field7.wav
        astra_core/kids_web/field8.wav
        astra_core/kids_web/field_guide.js
        astra_core/kids_web/retro.js
        astra_core/kids_web/jw_art.js
        astra_core/kids_web/jw_engine.js
        astra_core/kids_web/jw_font.js
        astra_core/kids_web/jw_input.js
        astra_core/kids_web/jw_levels.js
        astra_core/kids_web/jw_save.js
        astra_core/kids_web/jw_view.js
        astra_core/kids_web/jw_0.wav
        astra_core/kids_web/jw_1.wav
        astra_core/kids_web/jw_2.wav
        astra_core/kids_web/jw_bounce.wav
        astra_core/kids_web/jw_flag.wav
        astra_core/kids_web/jw_gem.wav
        astra_core/kids_web/jw_hurt.wav
        astra_core/kids_web/jw_jump.wav
        astra_core/kids_web/jw_win.wav
        astra_core/kids_web/twin_arcade.js
        astra_core/kids_web/arc_star.wav
        astra_core/kids_web/arc_jump.wav
        astra_core/kids_web/arc_boost.wav
        astra_core/kids_web/arc_thump.wav
        astra_core/kids_web/arc_rip.wav
        astra_core/kids_web/arc_pop.wav
        astra_core/kids_web/arc_win.wav
        astra_core/kids_web/garage_drive.js
        assets/heliopause.jpg
        assets/kids/kids_night_bg.jpg
        assets/kids/kids_bedtime_bg.jpg
        assets/kids/kids_garage_bg.jpg
        assets/kids/kids_launchpad_bg.jpg
        assets/kids/kids_space_bg.jpg
        assets/ambient/atomic.jpg
        assets/ambient/heliopause.jpg
        assets/ambient/deepspace.jpg
        assets/ambient/chronograph.jpg
        assets/ambient/minimal.jpg
        assets/fonts/Rajdhani-Regular.ttf
        assets/fonts/Rajdhani-Medium.ttf
        assets/fonts/Rajdhani-SemiBold.ttf
        assets/fonts/Rajdhani-OFL.txt
)

set_target_properties(appAstra PROPERTIES
    MACOSX_BUNDLE_GUI_IDENTIFIER org.astra.terminal
    MACOSX_BUNDLE_INFO_PLIST "${CMAKE_CURRENT_SOURCE_DIR}/macos/Info.plist.in"
    MACOSX_BUNDLE_BUNDLE_VERSION ${PROJECT_VERSION}
    MACOSX_BUNDLE_SHORT_VERSION_STRING ${PROJECT_VERSION_MAJOR}.${PROJECT_VERSION_MINOR}
    MACOSX_BUNDLE TRUE
    WIN32_EXECUTABLE TRUE
)

target_link_libraries(appAstra
    PRIVATE Qt6::Quick Qt6::QuickControls2 Qt6::Multimedia Qt6::Network
)

target_include_directories(appAstra PRIVATE voice media ui)
set(ASTRA_BUILD_CODE 146)
target_compile_definitions(appAstra PRIVATE ASTRA_VERSION="${PROJECT_VERSION}" ASTRA_BUILD_CODE=${ASTRA_BUILD_CODE})

if(ANDROID)
    set_target_properties(appAstra PROPERTIES
        QT_ANDROID_MIN_SDK_VERSION 28
        QT_ANDROID_PACKAGE_NAME org.astra.terminal
        QT_ANDROID_APP_NAME ASTRA
        QT_ANDROID_VERSION_CODE ${ASTRA_BUILD_CODE}
        QT_ANDROID_VERSION_NAME "${PROJECT_VERSION}"
        QT_ANDROID_PACKAGE_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/android"
    )
endif()

install(TARGETS appAstra
    BUNDLE DESTINATION .
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
)

include(cmake/AstraWake.cmake)
astra_link_wake(appAstra)
qt_finalize_executable(appAstra)

# Keep the backend in step with tablet builds; never install the APK automatically.
option(ASTRA_AUTO_DEPLOY_CORE "Deploy matching Core to Ubuntu after an Android APK build" ON)
set(ASTRA_DEPLOY_HOST "dadmin@192.168.68.85" CACHE STRING "SSH destination for Core deployments")
if(ANDROID AND ASTRA_AUTO_DEPLOY_CORE)
    find_package(Python3 REQUIRED COMPONENTS Interpreter)
    function(astra_attach_deployment)
        # QML registration can defer Qt finalization even with an explicit call.
        get_target_property(astra_finalized appAstra _qt_is_finalized)
        if(NOT astra_finalized)
            cmake_language(DEFER CALL astra_attach_deployment)
            return()
        endif()
        if(NOT TARGET appAstra_make_apk)
            message(FATAL_ERROR "Qt APK target unavailable; automatic Core deployment cannot be attached")
        endif()
        add_custom_command(TARGET appAstra_make_apk POST_BUILD
            COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/build-and-push"
                --deploy-only --host "${ASTRA_DEPLOY_HOST}"
                --apk "${CMAKE_CURRENT_BINARY_DIR}/android-build/build/outputs/apk/debug/android-build-debug.apk"
            COMMENT "Deploying matching ASTRA Core to Ubuntu"
            USES_TERMINAL VERBATIM
        )
    endfunction()
    cmake_language(DEFER CALL astra_attach_deployment)
endif()
