# Applies the SDK fixes this project needs. CMakeLists.txt runs it at configure
# time; it can also be run by hand:
#   cmake -DREXSDK_DIR=.. -P patch-sdk.cmake
# Running it again changes nothing. It stops if the SDK source is not recognized.

if(NOT REXSDK_DIR)
    message(FATAL_ERROR "REXSDK_DIR is required.")
endif()

# Content packages were mounted at "\Device\Content\N\". Guest paths lose their
# trailing separator, so opening the package root found no mount and the game
# discarded the XL DLC.
set(_file "${REXSDK_DIR}/src/xam/content_manager.cpp")
set(_old [[std::format("\\Device\\Content\\{0}\\", device_index)]])
set(_new [[std::format("\\Device\\Content\\{0}", device_index)]])

if(NOT EXISTS "${_file}")
    message(FATAL_ERROR "SDK source not found: ${_file}")
endif()
file(READ "${_file}" _text)
string(FIND "${_text}" "${_old}" _old_at)
string(FIND "${_text}" "${_new}" _new_at)
if(NOT _old_at EQUAL -1)
    string(REPLACE "${_old}" "${_new}" _text "${_text}")
    # file(CONFIGURE) adds a final newline of its own.
    string(REGEX REPLACE "\n$" "" _text "${_text}")
    # file(WRITE) would turn the line endings into CRLF on Windows.
    file(CONFIGURE OUTPUT "${_file}" CONTENT "@_text@" @ONLY NEWLINE_STYLE UNIX)
    message(STATUS "SDK patch applied: content package mount path")
elseif(_new_at EQUAL -1)
    message(FATAL_ERROR "SDK patch does not match ${_file}. Check the SDK version.")
endif()
