#!/usr/bin/env bash
# Opens the Linux launcher. Files can be given as arguments: launcher.sh --help
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
command -v python3 >/dev/null || { echo 'Python 3 is required / Hace falta Python 3.' >&2; exit 1; }
exec python3 "$script_dir/launcher/linux/main.py" "$@"
