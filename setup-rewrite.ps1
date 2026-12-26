# Optional model download. Run once after the regular setup.
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $python = '.venv/Scripts/python.exe'
    if (-not (Test-Path -LiteralPath $python)) { throw 'Run setup.ps1 first / Lancez d''abord setup.ps1.' }
    $spec = & $python -B -X utf8 -c "import json, rewrite; print(json.dumps([rewrite.REVISION, rewrite.FILES]))"
    if ($LASTEXITCODE) { throw 'Model manifest unavailable / Liste du modèle indisponible.' }
    $manifest = ConvertFrom-Json -InputObject $spec
    $rev = $manifest[0]
    $hashes = $manifest[1]
    if (-not $rev -or -not $hashes.PSObject.Properties.Name) { throw 'Invalid Qwen3 manifest' }
    $base = "https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/resolve/$rev"
    $folder = 'local/rewrite-model'
    New-Item -ItemType Directory -Force $folder | Out-Null
    foreach ($entry in $hashes.PSObject.Properties) {
        $name = $entry.Name
        $target = Join-Path $folder $name
        # Existing files are verified together by verify_model below.
        if (Test-Path -LiteralPath $target) { continue }
        Write-Output $name
        curl.exe --retry 3 -fLS --continue-at - "$base/$name" -o "$target.part"
        if ($LASTEXITCODE) { throw "Download failed / Chargement interrompu : $name" }
        & $python -B -c "import bgt, sys; bgt.check_download(*sys.argv[1:])" "$target.part" $entry.Value
        if ($LASTEXITCODE) {
            throw "Hash mismatch / Empreinte incorrecte : $name"
        }
        Move-Item -LiteralPath "$target.part" -Destination $target
    }
    & $python -B -X utf8 -c "from rewrite import verify_model; verify_model()"
    if ($LASTEXITCODE) { throw 'Model verification failed / Impossible de valider le modele.' }
    Write-Output 'Qwen3 ready / Qwen3 disponible'
} finally {
    Pop-Location
}
