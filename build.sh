#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# The SDK that contains the project, or the one that launcher.sh downloads.
sdk_root=$(dirname -- "$script_dir")
[[ -f "$sdk_root/CMakeLists.txt" && -d "$sdk_root/include/rex" ]] || sdk_root="$script_dir/rexglue-sdk"

# Extra arguments go to CMake: -DSW2_TU_PACKAGE=FILE -DSW2_DLC_ROOT=FOLDER
cmake --preset linux-amd64-release -S "$script_dir" \
    "-DREXSDK_DIR=$sdk_root" -DSW2_PGO=AUTO -DSW2_PREPARE_GAME=ON "$@"
cmake --build --preset linux-amd64-release --target samurai_warriors_2_codegen -j 6
cmake --preset linux-amd64-release -S "$script_dir"
# launcher.sh shows this as a new step.
echo 'SW2-STEP compile'
cmake --build --preset linux-amd64-release -j 6
