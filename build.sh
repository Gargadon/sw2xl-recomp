#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$script_dir/build-env.sh"

# Extra arguments go to CMake: -DSW2_TU_PACKAGE=FILE -DSW2_DLC_ROOT=FOLDER
# -DSW2_PREPARE_GAME=OFF builds again a game that is already prepared.
cmake --preset linux-amd64-release -S "$script_dir" \
    "-DREXSDK_DIR=$sdk_root" -DSW2_PGO=AUTO -DSW2_PREPARE_GAME=ON "$@"
cmake --build --preset linux-amd64-release --target samurai_warriors_2_codegen -j 6
cmake --preset linux-amd64-release -S "$script_dir"
# launcher.sh shows this as a new step.
echo 'SW2-STEP compile'
cmake --build --preset linux-amd64-release -j 6
# Normally the preparation has built it already.
cmake --build --preset linux-amd64-release --target sw2_install_dlc -j 6
