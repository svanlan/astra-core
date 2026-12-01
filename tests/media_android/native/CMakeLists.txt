cmake_minimum_required(VERSION 3.16)
project(AstraNativeMediaProbe LANGUAGES CXX)
find_package(Qt6 6.12 REQUIRED COMPONENTS Gui Multimedia Qml Network)
qt_standard_project_setup(REQUIRES 6.12)
qt_add_executable(appMediaProbe main.cpp ../../../media/MediaController.cpp ../../../media/MediaController.h
    ../../../voice/CoreClient.cpp ../../../voice/CoreClient.h ../../../voice/CoreClientObservatory.cpp ../../../voice/CoreClientAdult.cpp)
target_include_directories(appMediaProbe PRIVATE ../../../media ../../../voice)
target_link_libraries(appMediaProbe PRIVATE Qt6::Gui Qt6::Multimedia Qt6::Qml Qt6::Network)
set(package "${CMAKE_CURRENT_BINARY_DIR}/probe-package")
file(MAKE_DIRECTORY "${package}/src/org/astra/terminal")
configure_file(../../../android/AndroidManifest.xml "${package}/AndroidManifest.xml" COPYONLY)
foreach(name NativeMediaBridge CoreTokenStore)
    configure_file("../../../android/src/org/astra/terminal/${name}.java" "${package}/src/org/astra/terminal/${name}.java" COPYONLY)
endforeach()
set_target_properties(appMediaProbe PROPERTIES QT_ANDROID_PACKAGE_NAME org.astra.medianativeprobe
    QT_ANDROID_MIN_SDK_VERSION 28 QT_ANDROID_APP_NAME "ASTRA native media probe"
    QT_ANDROID_VERSION_CODE 1 QT_ANDROID_VERSION_NAME "1" QT_ANDROID_PACKAGE_SOURCE_DIR "${package}")
