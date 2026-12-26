# Préparation explicite en ligne. L'application elle-même reste hors ligne.
param([ValidateSet("Auto", "CPU", "CUDA", "ROCm", "Existing", "Demo")][string]$Engine = "Auto",
      [switch]$WithQwen, [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if ($Engine -eq 'Demo') {
        Write-Host 'Live demo / Démo en direct · Auto + M2M100 (~1.94 GB) + Qwen3 (~8 GB)'
        $Engine = 'Auto'
        $WithQwen = $true
    }
    $probe = "import torch, tkinter, zstandard, sentencepiece, sacremoses, numpy, transformers; from engine import select_device; from transformers import Qwen2TokenizerFast, Qwen3ForCausalLM; print('PyTorch', torch.__version__, select_device()[1])"
    if ($CheckOnly) {
        if (-not (Test-Path .venv/Scripts/python.exe)) { throw 'Python missing. Run Install.cmd.' }
        & .venv/Scripts/python.exe -B -X utf8 -c $probe
        if ($LASTEXITCODE) { throw 'Missing dependencies. Run Install.cmd.' }
        & .venv/Scripts/python.exe -B -X utf8 -c "import bgt; bgt.verify_model_files(bgt.LOCAL/'model')"
        if ($LASTEXITCODE) { throw 'M2M100 missing or invalid. Run Install.cmd.' }
        if ($WithQwen) {
            & .venv/Scripts/python.exe -B -X utf8 -c "from rewrite import verify_model; verify_model()"
            if ($LASTEXITCODE) { throw 'Qwen3 missing or invalid. Run Install.cmd.' }
        }
        Write-Output 'OK - Verification hors ligne / Offline check'
        return
    }
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        throw 'uv missing. Run Install.cmd or winget install --id=astral-sh.uv -e'
    }
    if (-not (Get-Command curl.exe -ErrorAction SilentlyContinue)) { throw 'curl.exe missing' }
    if (-not (Test-Path .venv/Scripts/python.exe)) {
        uv venv --python 3.12 .venv
        if ($LASTEXITCODE) { throw 'Création de .venv impossible' }
    }
    if ($Engine -eq 'Auto') {
        if (Test-Path -LiteralPath .venv/Lib/site-packages/torch) { $Engine = 'Existing' }
        else { $Engine = 'CPU' }
    }
    if ($Engine -eq 'ROCm') {
        $amd = 'https://repo.radeon.com/rocm/windows/rocm-rel-7.2.1'
        # Empreintes calculées depuis les artefacts AMD officiels le 2026-12-26.
        $artifacts = @(
            @{ Name = 'rocm_sdk_core-7.2.1-py3-none-win_amd64.whl'; Url = "$amd/rocm_sdk_core-7.2.1-py3-none-win_amd64.whl"; Hash = 'f68989d48df71cbfc3cb68bf705dc37c0f56e9666feddb59a1a0f5ff7539fe1c' },
            @{ Name = 'rocm_sdk_devel-7.2.1-py3-none-win_amd64.whl'; Url = "$amd/rocm_sdk_devel-7.2.1-py3-none-win_amd64.whl"; Hash = '19e6ee67e13432b7c1e8a4077df795dcb1239546ae314700c4b4d97e5b4b8f63' },
            @{ Name = 'rocm_sdk_libraries_custom-7.2.1-py3-none-win_amd64.whl'; Url = "$amd/rocm_sdk_libraries_custom-7.2.1-py3-none-win_amd64.whl"; Hash = 'c7fe0b0731af8896093ff69e11496830d3cb6a4aed73e895c60b7cbdc200be92' },
            @{ Name = 'rocm-7.2.1.tar.gz'; Url = "$amd/rocm-7.2.1.tar.gz"; Hash = '9084902eaa69213a00a90784ad89e6e5fe73c702df0cc6cc3a70d777c7a6142b' },
            @{ Name = 'torch-2.9.1+rocm7.2.1-cp312-cp312-win_amd64.whl'; Url = "$amd/torch-2.9.1%2Brocm7.2.1-cp312-cp312-win_amd64.whl"; Hash = 'e88bf270163b48f7f27f7ea3db5ffb3be4ba107301933022bcb3c6ddedfeeabb' }
        )
        $wheelDir = 'local/setup'
        New-Item -ItemType Directory -Force $wheelDir | Out-Null
        foreach ($artifact in $artifacts) {
            $file = Join-Path $wheelDir $artifact.Name
            if (Test-Path -LiteralPath $file) {
                & .venv/Scripts/python.exe -B -c "import bgt, sys; bgt.check_download(*sys.argv[1:])" $file $artifact.Hash
                if ($LASTEXITCODE) { Remove-Item -LiteralPath $file -Force }
            }
            if (-not (Test-Path -LiteralPath $file)) {
                $partial = "$file.part"
                curl.exe --retry 3 -fLS $artifact.Url -o $partial
                if ($LASTEXITCODE) { throw "Échec du téléchargement de $($artifact.Name)" }
                & .venv/Scripts/python.exe -B -c "import bgt, sys; bgt.check_download(*sys.argv[1:])" $partial $artifact.Hash
                if ($LASTEXITCODE) { throw "Empreinte invalide pour $($artifact.Name)" }
                Move-Item -LiteralPath $partial -Destination $file
            }
        }
        $packages = @($artifacts | ForEach-Object { Join-Path $wheelDir $_.Name })
        uv pip install --python .venv/Scripts/python.exe $packages
        if ($LASTEXITCODE) { throw 'Installation de PyTorch ROCm impossible' }
    } elseif ($Engine -in @('CPU', 'CUDA')) {
        $flavor = if ($Engine -eq 'CPU') { 'cpu' } else { 'cu128' }
        $wheelName = "torch-2.9.1+$flavor-cp312-cp312-win_amd64.whl"
        $wheelUrl = "https://download-r2.pytorch.org/whl/$flavor/torch-2.9.1%2B$flavor-cp312-cp312-win_amd64.whl"
        $wheelHash = if ($Engine -eq 'CPU') {
            'a4e06b4f441675d26b462123c8a83e77c55f1ec8ebc081203be2db1ea8054add'
        } else {
            '3a01f0b64c10a82d444d9fd06b3e8c567b1158b76b2764b8f51bfd8f535064b0'
        }
        $wheelDir = 'local/setup'
        $wheel = Join-Path $wheelDir $wheelName
        New-Item -ItemType Directory -Force $wheelDir | Out-Null
        if (Test-Path -LiteralPath $wheel) {
            & .venv/Scripts/python.exe -B -c "import bgt, sys; bgt.check_download(*sys.argv[1:])" $wheel $wheelHash
            if ($LASTEXITCODE) { Remove-Item -LiteralPath $wheel -Force }
        }
        if (-not (Test-Path -LiteralPath $wheel)) {
            $partial = "$wheel.part"
            curl.exe --retry 3 -fLS $wheelUrl -o $partial
            if ($LASTEXITCODE) { throw "Échec du téléchargement de PyTorch $Engine" }
            & .venv/Scripts/python.exe -B -c "import bgt, sys; bgt.check_download(*sys.argv[1:])" $partial $wheelHash
            if ($LASTEXITCODE) { throw "Empreinte PyTorch $Engine invalide" }
            Move-Item -LiteralPath $partial -Destination $wheel
        }
        uv pip install --python .venv/Scripts/python.exe $wheel --index-url "https://download.pytorch.org/whl/$flavor"
        if ($LASTEXITCODE) { throw "Installation de PyTorch $Engine impossible" }
    }
    uv pip install --python .venv/Scripts/python.exe --require-hashes -r requirements.txt
    if ($LASTEXITCODE) { throw 'Installation des dépendances verrouillées impossible' }
    & .venv/Scripts/python.exe -B -X utf8 -c $probe
    if ($LASTEXITCODE) { throw 'Environnement incomplet' }

    $spec = & .venv/Scripts/python.exe -B -X utf8 -c "import json, bgt; print(json.dumps([bgt.MODEL_REVISION, bgt.MODEL_FILES]))"
    if ($LASTEXITCODE) { throw 'Manifeste M2M100 indisponible' }
    # Windows PowerShell 5.1 and PowerShell 7 enumerate JSON arrays differently in a pipeline.
    $manifest = ConvertFrom-Json -InputObject $spec
    $revision = $manifest[0]
    $hashes = $manifest[1]
    if (-not $revision -or -not $hashes.PSObject.Properties.Name) { throw 'Invalid M2M100 manifest' }
    $base = "https://huggingface.co/facebook/m2m100_418M/resolve/$revision"
    New-Item -ItemType Directory -Force local/model | Out-Null
    foreach ($entry in $hashes.PSObject.Properties) {
        $name = $entry.Name
        $hash = $entry.Value
        $file = "local/model/$name"
        # Existing files are verified together by verify_model_files below.
        if (Test-Path -LiteralPath $file) { continue }
        curl.exe --retry 3 -fLS --continue-at - "$base/$name" -o "$file.part"
        if ($LASTEXITCODE) { throw "Échec du téléchargement de $name" }
        & .venv/Scripts/python.exe -B -c "import bgt, sys; bgt.check_download(*sys.argv[1:])" "$file.part" $hash
        if ($LASTEXITCODE) { throw "Fichier invalide : $name" }
        Move-Item -LiteralPath "$file.part" -Destination $file
    }
    $revisionFile = 'local/model/revision.txt'
    if (Test-Path -LiteralPath $revisionFile) {
        if ((Get-Content -LiteralPath $revisionFile -Raw).Trim() -ne $revision) {
            throw 'Révision M2M100 existante inattendue.'
        }
    } else {
        $revision | Set-Content -LiteralPath $revisionFile -Encoding ascii
    }
    & .venv/Scripts/python.exe -B -X utf8 -c "from pathlib import Path; from bgt import verify_model_files; verify_model_files(Path('local/model'))"
    if ($LASTEXITCODE) { throw 'Vérification des fichiers M2M100 impossible' }
    if ($WithQwen) { & ./setup-rewrite.ps1 }
    & ./build.ps1
    Write-Output 'OK - Lancez / Start BadGameTranslator.exe'
} finally {
    Pop-Location
}
