$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'run.ps1') '--gpu.d3d12.render_target_path=rtv' @args
exit $LASTEXITCODE
