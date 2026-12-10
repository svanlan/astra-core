cmake_minimum_required(VERSION 3.19)
project(AstraObservatoryUiTests LANGUAGES CXX)
find_package(Qt6 6.12 REQUIRED COMPONENTS Quick QuickControls2 QuickTest)
qt_standard_project_setup(REQUIRES 6.12)
qt_add_executable(observatory_ui_test main.cpp)
file(GLOB ui_files CONFIGURE_DEPENDS
    ../../components/*.qml ../../screens/*.qml ../../theme/*.qml ../../widgets/*.qml)
foreach(file IN LISTS ui_files)
    file(RELATIVE_PATH alias "${CMAKE_CURRENT_SOURCE_DIR}/../.." "${file}")
    set_source_files_properties("${file}" PROPERTIES QT_RESOURCE_ALIAS "${alias}")
endforeach()
set_source_files_properties(../../assets/fonts/Rajdhani-Regular.ttf PROPERTIES QT_RESOURCE_ALIAS assets/fonts/Rajdhani-Regular.ttf)
set_source_files_properties(../../assets/fonts/Rajdhani-Medium.ttf PROPERTIES QT_RESOURCE_ALIAS assets/fonts/Rajdhani-Medium.ttf)
set_source_files_properties(../../assets/fonts/Rajdhani-SemiBold.ttf PROPERTIES QT_RESOURCE_ALIAS assets/fonts/Rajdhani-SemiBold.ttf)
set_source_files_properties(../../Main.qml PROPERTIES QT_RESOURCE_ALIAS Main.qml)
set_source_files_properties(../../theme/Theme.qml ../../theme/MockState.qml
    ../../theme/DashboardRegistry.qml ../../theme/ClockPreferences.qml VoiceController.qml PROPERTIES QT_QML_SINGLETON_TYPE TRUE)
qt_add_qml_module(observatory_ui_test URI Astra
    SOURCES ../../media/EmbeddedVideo.cpp ../../media/EmbeddedVideo.h
        ../../ui/AppearanceSettings.cpp ../../ui/AppearanceSettings.h
    QML_FILES VoiceController.qml ../../Main.qml ${ui_files}
    RESOURCES ../../assets/fonts/Rajdhani-Regular.ttf ../../assets/fonts/Rajdhani-Medium.ttf ../../assets/fonts/Rajdhani-SemiBold.ttf)
target_include_directories(observatory_ui_test PRIVATE ../../media ../../ui)
target_compile_definitions(observatory_ui_test PRIVATE ASTRA_SOURCE_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.." QUICK_TEST_SOURCE_DIR="${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(observatory_ui_test PRIVATE Qt6::QuickTest Qt6::Quick Qt6::QuickControls2)
enable_testing()
add_test(NAME observatory_ui COMMAND observatory_ui_test -platform offscreen)
