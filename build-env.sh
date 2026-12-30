# Sets sdk_root. The build scripts load it after setting script_dir.
# The SDK is the folder that contains the project when its version is the one of
# the manifest, or ./rexglue-sdk, which the launcher downloads.
# Keep these rules in step with build-env.ps1 and both launchers.
sdk_wanted=$(sed -n 's/^sdk_version *= *"\([0-9.]*\)".*/\1/p' "$script_dir/samurai_warriors_2_manifest.toml")
sdk_matches() {
    [[ -f "$1/CMakeLists.txt" && -d "$1/include/rex" ]] || return 1
    if [[ -f "$1/.sw2-version" ]]; then
        [[ "$(tr -d '[:space:]' < "$1/.sw2-version")" == "v$sdk_wanted" ]]
    else
        # v0.16.1 calls itself 0.16.0, so the last number is not compared.
        local version
        version=$(sed -n 's/^ *VERSION \([0-9][0-9.]*\).*/\1/p' "$1/CMakeLists.txt" | head -n 1)
        [[ "${version%.*}" == "${sdk_wanted%.*}" ]]
    fi
}
sdk_root=$(dirname -- "$script_dir")
sdk_matches "$sdk_root" || sdk_root="$script_dir/rexglue-sdk"
sdk_matches "$sdk_root" || { echo "ReXGlue SDK $sdk_wanted not found. Run launcher.sh to download it." >&2; exit 1; }
