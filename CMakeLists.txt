# sw2xl-recomp - Samurai Warriors 2: Xtreme Legends for ReXGlue
#
# The SDK provides rexglue_project and the rexglue_setup_* functions (0.16.0+).

cmake_minimum_required(VERSION 3.25)
project(sw2xl_recomp LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(SW2_PGO "AUTO" CACHE STRING
    "PGO mode: AUTO, OFF, GENERATE, or USE (AUTO uses a matching local profile when present)")
set_property(CACHE SW2_PGO PROPERTY STRINGS AUTO OFF GENERATE USE)
set(SW2_PGO_PROFILE "${CMAKE_CURRENT_SOURCE_DIR}/pgo/sw2.profdata" CACHE FILEPATH
    "Merged Clang instrumentation profile used when SW2_PGO=USE")

# The generated base-game target and the XL module retain these identifiers:
# they are part of the ReXGlue-generated ABI, not this project's public name.
if(NOT DEFINED REXGLUE_HOST_TARGET)
    set(REXGLUE_HOST_TARGET samurai_warriors_2)
endif()
set(REXSDK_DIR "" CACHE PATH "Path to the rexglue-sdk source tree")
option(SW2_PERF_COUNTERS "Release build with the SDK per frame counters (needs REXSDK_DIR)" OFF)
if(SW2_PERF_COUNTERS)
    # The SDK only defines this outside Release, where the game code is slower.
    add_compile_definitions(REXGLUE_ENABLE_PERF_COUNTERS)
endif()
if(REXSDK_DIR)
    # The SDK tree is never edited by hand; its fixes live in this script.
    include("${CMAKE_CURRENT_SOURCE_DIR}/patch-sdk.cmake")
    add_subdirectory("${REXSDK_DIR}" rexglue-sdk)
    if(SW2_PERF_COUNTERS)
        # The SDK writes its binaries to one folder for every build. Keep the
        # instrumented ones apart, so they never replace those of the normal build.
        function(sw2_isolate_outputs directory)
            get_property(targets DIRECTORY "${directory}" PROPERTY BUILDSYSTEM_TARGETS)
            foreach(target IN LISTS targets)
                get_target_property(type ${target} TYPE)
                if(type MATCHES "^(EXECUTABLE|SHARED_LIBRARY|MODULE_LIBRARY|STATIC_LIBRARY)$")
                    set_target_properties(${target} PROPERTIES
                        RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/sdk-bin"
                        LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/sdk-bin"
                        ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/sdk-bin")
                endif()
            endforeach()
            get_property(children DIRECTORY "${directory}" PROPERTY SUBDIRECTORIES)
            foreach(child IN LISTS children)
                sw2_isolate_outputs("${child}")
            endforeach()
        endfunction()
        sw2_isolate_outputs("${REXSDK_DIR}")
    endif()
else()
    find_package(rexglue 0.16.0 REQUIRED CONFIG)
endif()
rexglue_project(samurai_warriors_2 OUTPUT_DIR generated/default)

set(sw2_game_root "${CMAKE_CURRENT_SOURCE_DIR}/../Samurai Warriors 2 (USA, Europe)")
set(sw2_tu_directory "${sw2_game_root}/Samurai Warriors 2 Title Update #3")
option(SW2_PREPARE_GAME "Prepare Title Update and XL from original packages" ON)

# Console tools. They share the output folder of the game, where
# sw2_prepare_xl stages the SDK modules that both load at runtime.
add_executable(sw2_prepare_xl EXCLUDE_FROM_ALL src/prepare_xl.cpp)
target_link_libraries(sw2_prepare_xl PRIVATE rex::sdk)
rexglue_configure_target(sw2_prepare_xl)
add_executable(sw2_install_dlc EXCLUDE_FROM_ALL src/install_dlc_main.cpp src/dlc_installer.cpp)
target_link_libraries(sw2_install_dlc PRIVATE rex::sdk)
rexglue_configure_target(sw2_install_dlc NO_COPY)
# One target stages at a time, so parallel builds never copy the same DLL twice.
add_dependencies(sw2_install_dlc sw2_prepare_xl)

# Codegen requires the original Xbox module, before the native XL DLL exists.
if(SW2_PREPARE_GAME)
if(WIN32)
    set(sw2_default_dlc_root "D:/Samurai Warriors 2 XL")
else()
    set(sw2_default_dlc_root "${CMAKE_CURRENT_SOURCE_DIR}/../Samurai Warriors 2 XL")
endif()
set(SW2_DLC_ROOT "${sw2_default_dlc_root}" CACHE PATH "Local XL STFS packages")
add_custom_target(sw2_prepare_xl_module
    COMMAND $<TARGET_FILE:sw2_prepare_xl> "${SW2_DLC_ROOT}"
        "${CMAKE_CURRENT_SOURCE_DIR}/../Samurai Warriors 2 (USA, Europe)/SW2XL_US.dll"
    DEPENDS sw2_prepare_xl
    VERBATIM)
add_dependencies(samurai_warriors_2_codegen sw2_prepare_xl_module)

set(SW2_TU_PACKAGE "${sw2_tu_directory}/TU_15KU1UL_000000C000000.00000000000O3"
    CACHE FILEPATH "Original Title Update #3 STFS container")
if(NOT EXISTS "${SW2_TU_PACKAGE}" OR IS_DIRECTORY "${SW2_TU_PACKAGE}")
    message(FATAL_ERROR "Title Update #3 package not found: ${SW2_TU_PACKAGE}. Set SW2_TU_PACKAGE.")
endif()
if(NOT IS_DIRECTORY "${SW2_DLC_ROOT}")
    message(FATAL_ERROR "XL DLC directory not found: ${SW2_DLC_ROOT}. Set SW2_DLC_ROOT.")
endif()
add_custom_target(sw2_prepare_title_update
    COMMAND $<TARGET_FILE:sw2_prepare_xl> --tu "${SW2_TU_PACKAGE}"
        "${sw2_game_root}/default.xex" "${sw2_tu_directory}"
    DEPENDS sw2_prepare_xl
    VERBATIM)
# Serialize preparation even when the build runs with multiple jobs:
# Title Update #3 -> original XL module -> codegen -> native compilation.
add_dependencies(sw2_prepare_xl_module sw2_prepare_title_update)
add_custom_target(sw2_install_dlc_content
    COMMAND $<TARGET_FILE:sw2_install_dlc> "${sw2_game_root}" "${SW2_DLC_ROOT}"
        "${CMAKE_CURRENT_SOURCE_DIR}/userdata"
    DEPENDS sw2_install_dlc sw2_prepare_xl_module
    VERBATIM)
add_dependencies(samurai_warriors_2_codegen sw2_install_dlc_content)
else()
    foreach(sw2_prepared_file IN ITEMS
            "${sw2_game_root}/SW2XL_US.dll"
            "${sw2_tu_directory}/default.xex"
            "${sw2_tu_directory}/default.xexp")
        if(NOT EXISTS "${sw2_prepared_file}" OR IS_DIRECTORY "${sw2_prepared_file}")
            message(FATAL_ERROR "Prepared game file missing: ${sw2_prepared_file}. Run build first.")
        endif()
    endforeach()
endif()

# Sources
set(SAMURAIWARRIORS2_SOURCES
    src/main.cpp
    src/heap_diagnostics.cpp
    src/event_fix.cpp
    src/gpu_wait.cpp
    src/input_diagnostics.cpp
    src/dlc_installer.cpp
)

if(WIN32)
    add_executable(samurai_warriors_2 WIN32 ${SAMURAIWARRIORS2_SOURCES})
else()
    add_executable(samurai_warriors_2 ${SAMURAIWARRIORS2_SOURCES})
endif()

rexglue_setup_target(samurai_warriors_2)

# The installed SDK toolchain leaves CMAKE_CXX_FLAGS_RELEASE empty. Generated
# guest code is prohibitively slow without compiler optimization, affecting
# video playback, simulation speed, and how often the game polls input.
foreach(sw2_target IN ITEMS
        samurai_warriors_2
        samurai_warriors_2_recompiled
        samurai_warriors_2_SW2XL_US)
    if(TARGET ${sw2_target})
        target_compile_options(${sw2_target} PRIVATE
            $<$<CONFIG:Release>:-O3>
            $<$<CONFIG:Release>:-DNDEBUG>
            $<$<CONFIG:Release>:-flto=thin>
        )
        if(SW2_PGO STREQUAL "GENERATE")
            target_compile_options(${sw2_target} PRIVATE -fprofile-instr-generate)
            target_link_options(${sw2_target} PRIVATE -fprofile-instr-generate)
        elseif(SW2_PGO STREQUAL "AUTO" OR SW2_PGO STREQUAL "USE")
            if(NOT EXISTS "${SW2_PGO_PROFILE}")
                if(SW2_PGO STREQUAL "USE")
                    message(FATAL_ERROR "PGO profile not found: ${SW2_PGO_PROFILE}")
                endif()
                message(STATUS "PGO profile not found; building without PGO: ${SW2_PGO_PROFILE}")
            else()
                message(STATUS "Using PGO profile: ${SW2_PGO_PROFILE}")
                target_compile_options(${sw2_target} PRIVATE
                    "-fprofile-instr-use=${SW2_PGO_PROFILE}")
                target_link_options(${sw2_target} PRIVATE
                    "-fprofile-instr-use=${SW2_PGO_PROFILE}")
            endif()
        elseif(NOT SW2_PGO STREQUAL "OFF")
            message(FATAL_ERROR "SW2_PGO must be AUTO, OFF, GENERATE, or USE")
        endif()
    endif()
endforeach()

foreach(sw2_link_target IN ITEMS samurai_warriors_2 samurai_warriors_2_SW2XL_US)
    if(TARGET ${sw2_link_target})
        target_link_options(${sw2_link_target} PRIVATE
            $<$<CONFIG:Release>:-flto=thin>)
        if(WIN32)
            target_link_options(${sw2_link_target} PRIVATE
                $<$<CONFIG:Release>:-Wl,/OPT:REF>
                $<$<CONFIG:Release>:-Wl,/OPT:ICF>)
        endif()
    endif()
endforeach()

if(TARGET samurai_warriors_2_SW2XL_US)
    target_sources(samurai_warriors_2_SW2XL_US PRIVATE src/event_fix.cpp src/gpu_wait_xl.cpp)
    if(WIN32)
        add_custom_command(OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/sw2_patch_xl_codegen.stamp"
            COMMAND powershell -NoProfile -ExecutionPolicy Bypass
                -File "${CMAKE_CURRENT_SOURCE_DIR}/patch-xl-codegen.ps1"
            COMMAND ${CMAKE_COMMAND} -E touch "${CMAKE_CURRENT_BINARY_DIR}/sw2_patch_xl_codegen.stamp"
            DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/generated/default/codegen.build.stamp"
                "${CMAKE_CURRENT_SOURCE_DIR}/generated/sw2xl_us/samurai_warriors_2_init.cpp"
                "${CMAKE_CURRENT_SOURCE_DIR}/patch-xl-codegen.ps1"
            VERBATIM)
    else()
        add_custom_command(OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/sw2_patch_xl_codegen.stamp"
            COMMAND bash "${CMAKE_CURRENT_SOURCE_DIR}/patch-xl-codegen.sh"
            COMMAND ${CMAKE_COMMAND} -E touch "${CMAKE_CURRENT_BINARY_DIR}/sw2_patch_xl_codegen.stamp"
            DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/generated/default/codegen.build.stamp"
                "${CMAKE_CURRENT_SOURCE_DIR}/generated/sw2xl_us/samurai_warriors_2_init.cpp"
                "${CMAKE_CURRENT_SOURCE_DIR}/patch-xl-codegen.sh"
            VERBATIM)
    endif()
    add_custom_target(sw2_patch_xl_codegen
        DEPENDS "${CMAKE_CURRENT_BINARY_DIR}/sw2_patch_xl_codegen.stamp")
    # Codegen rewrites module_registry.cpp. Ensure this project-side patch
    # always runs after it, rather than racing its generated outputs.
    add_dependencies(sw2_patch_xl_codegen samurai_warriors_2_codegen)
    add_dependencies(samurai_warriors_2_SW2XL_US sw2_patch_xl_codegen)
    add_dependencies(samurai_warriors_2 sw2_patch_xl_codegen)
endif()

# Movies: a small FFmpeg with only the WMV9 decoder, built from the sources that
# come with the SDK. The one of the SDK has no video decoders and is private to it.
# An installed SDK has no sources, and the library of the game decodes the movies.
set(sw2_ffmpeg "${REXSDK_DIR}/thirdparty/FFmpeg")
if(REXSDK_DIR AND EXISTS "${sw2_ffmpeg}/libavcodec/vc1dec.c")
    enable_language(C)
    set(sw2_movie_sources src/movie_decoder.c)
    foreach(name IN ITEMS
        allcodecs avcodec avpacket bitstream bitstream_filters blockdsp bsf codec_desc
        codec_par decode encode error_resilience faanidct h263 h263data h263dec h263dsp
        h264chroma hpeldsp idctdsp intrax8 intrax8dsp ituh263dec jrevdct mathtables me_cmp
        mpeg4video mpeg4videodec mpeg_er mpegpicture mpegutils mpegvideo mpegvideodata
        mpegvideodsp mpegvideo_motion msmpeg4 msmpeg4data msmpeg4dec null_bsf options
        profiles pthread pthread_frame pthread_slice qpeldsp rl simple_idct startcode utils
        vc1 vc1_block vc1data vc1dec vc1dsp vc1_loopfilter vc1_mc videodsp wmv2data
        wmv2dsp)
        list(APPEND sw2_movie_sources "${sw2_ffmpeg}/libavcodec/${name}.c")
    endforeach()
    foreach(name IN ITEMS
        avstring bprint buffer channel_layout cpu dict error eval fifo file_open frame
        hwcontext imgutils log mathematics mem opt parseutils pixdesc random_seed rational
        reverse samplefmt sha slicethread time utils video_enc_params)
        list(APPEND sw2_movie_sources "${sw2_ffmpeg}/libavutil/${name}.c")
    endforeach()
    set(SW2_VC1_SOURCE "${sw2_ffmpeg}/libavcodec/vc1_pred.c")
    set(SW2_VC1_OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/movie_ffmpeg/vc1_pred.c")
    include("${CMAKE_CURRENT_SOURCE_DIR}/src/movie_ffmpeg/patch-vc1.cmake")
    set_source_files_properties("${SW2_VC1_OUTPUT}" PROPERTIES
        INCLUDE_DIRECTORIES "${sw2_ffmpeg}/libavcodec")
    list(APPEND sw2_movie_sources "${SW2_VC1_OUTPUT}")
    add_library(sw2_movie_decoder STATIC ${sw2_movie_sources})
    # src/movie_ffmpeg goes first: its config.h and lists replace those of FFmpeg.
    target_include_directories(sw2_movie_decoder PRIVATE src/movie_ffmpeg "${sw2_ffmpeg}"
        "${sw2_ffmpeg}/compat/atomics/$<IF:$<BOOL:${WIN32}>,win32,gcc>")
    target_compile_definitions(sw2_movie_decoder PRIVATE HAVE_AV_CONFIG_H _USE_MATH_DEFINES)
    # The toolchain of the SDK leaves the Release flags empty.
    target_compile_options(sw2_movie_decoder PRIVATE
        -w $<$<CONFIG:Release>:-O3> $<$<CONFIG:Release>:-DNDEBUG>)
    set_target_properties(sw2_movie_decoder PROPERTIES
        C_VISIBILITY_PRESET hidden POSITION_INDEPENDENT_CODE ON)
    if(WIN32)
        target_link_libraries(sw2_movie_decoder PRIVATE bcrypt)
    endif()
    target_sources(samurai_warriors_2 PRIVATE src/movie_hook.cpp)
    target_link_libraries(samurai_warriors_2 PRIVATE sw2_movie_decoder)
    if(TARGET samurai_warriors_2_SW2XL_US)
        target_sources(samurai_warriors_2_SW2XL_US PRIVATE src/movie_hook_xl.cpp)
        target_link_libraries(samurai_warriors_2_SW2XL_US PRIVATE sw2_movie_decoder)
    endif()
endif()

# Retain native function addresses for diagnosing Windows crash dumps.
if(WIN32)
    target_link_options(samurai_warriors_2 PRIVATE "-Wl,/MAP")
    if(TARGET samurai_warriors_2_SW2XL_US)
        target_link_options(samurai_warriors_2_SW2XL_US PRIVATE
            "-Wl,/MAP:${CMAKE_CURRENT_BINARY_DIR}/samurai_warriors_2_SW2XL_US.map")
    endif()
endif()
