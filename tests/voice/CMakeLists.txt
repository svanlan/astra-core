cmake_minimum_required(VERSION 3.19)
project(AstraVoiceTests LANGUAGES CXX)
set(CMAKE_AUTOMOC ON)
set(CMAKE_CXX_STANDARD 17)
find_package(Qt6 6.12 REQUIRED COMPONENTS Test Quick Network Multimedia)
add_executable(voice_test VoiceTest.cpp ../../voice/RelayClient.cpp ../../voice/RelayClient.h ../../voice/VoiceController.cpp ../../voice/VoiceController.h
 ../../voice/CoreClientRemote.cpp ../../voice/CoreClient.cpp ../../voice/CoreClient.h ../../voice/CoreClientObservatory.cpp ../../voice/CoreClientAdult.cpp
 ../../voice/MicrophoneCapture.cpp ../../voice/MicrophoneCapture.h ../../voice/PcmWav.cpp
 ../../voice/WakeWordEngine.cpp ../../voice/WakeWordEngine.h ../../voice/HandsFreeController.cpp ../../voice/HandsFreeController.h
 ../../media/MediaController.cpp ../../media/MediaController.h)
target_include_directories(voice_test PRIVATE ../../voice ../../media)
target_link_libraries(voice_test PRIVATE Qt6::Test Qt6::Quick Qt6::Network Qt6::Multimedia)
target_compile_definitions(voice_test PRIVATE ASTRA_VERSION="test" ASTRA_BUILD_CODE=94)
enable_testing()
add_test(NAME voice COMMAND voice_test -platform offscreen)

include(../../cmake/AstraWake.cmake)
astra_link_wake(voice_test)
