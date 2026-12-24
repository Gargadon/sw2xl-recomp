#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
sdk_root=$(dirname -- "$script_dir")
build_dir="$script_dir/out/build/linux-amd64-release"
exe="$build_dir/samurai_warriors_2"

[[ -x "$exe" ]] || { echo 'Run build.sh first.' >&2; exit 1; }
launch_args=("$@")
# True when the user already gave a setting, by its current or its pre-0.15 name.
has_option() {
    local option arg
    for option in "$@"; do
        for arg in "${launch_args[@]}"; do
            [[ "$arg" == "--$option" || "$arg" == "--$option="* || "$arg" == "--no-$option" ]] && return 0
        done
    done
    return 1
}
has_option ui.fullscreen fullscreen || launch_args+=(--no-ui.fullscreen)
has_option hid.mnk_mode mnk_mode || launch_args+=(--hid.mnk_mode)
has_option hid.drivers || launch_args+=(--hid.drivers=sdl3)
has_option log.level log_level || launch_args+=(--log.level=warn)
has_option gpu.vulkan.render_target_path || launch_args+=(--gpu.vulkan.render_target_path=fbo)
has_option app.user_root user_data_root || launch_args+=("--app.user_root=$script_dir/userdata")
has_option app.cache_root cache_root || launch_args+=("--app.cache_root=$script_dir/cache")

cd -- "$build_dir"
exec "$exe" \
    "--title.game_root=$sdk_root/Samurai Warriors 2 (USA, Europe)" \
    "${launch_args[@]}"
