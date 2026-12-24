#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exe="$root/samurai_warriors_2"
game="$root/game"
[[ -f "$game/default.xex" ]] || { echo 'Game data is missing from the bundle/game directory.' >&2; exit 1; }
export LD_LIBRARY_PATH="$root${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

args=("$@")
# True when the user already gave a setting, by its current or its pre-0.15 name.
has_option() {
    local option arg
    for option in "$@"; do
        for arg in "${args[@]}"; do
            [[ "$arg" == "--$option" || "$arg" == "--$option="* || "$arg" == "--no-$option" ]] && return 0
        done
    done
    return 1
}
has_option ui.fullscreen fullscreen || args+=(--no-ui.fullscreen)
has_option hid.mnk_mode mnk_mode || args+=(--hid.mnk_mode)
has_option hid.drivers || args+=(--hid.drivers=sdl3)
has_option log.level log_level || args+=(--log.level=warn)
has_option gpu.vulkan.render_target_path || args+=(--gpu.vulkan.render_target_path=fbo)
has_option app.user_root user_data_root || args+=("--app.user_root=$root/userdata")
has_option app.cache_root cache_root || args+=("--app.cache_root=$root/cache")

cd -- "$root"
exec "$exe" "--title.game_root=$game" "${args[@]}"
