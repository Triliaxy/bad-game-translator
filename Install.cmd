@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Bad Game Translator  /  Installation Windows x64
echo Fermez BGT. Installation en ligne. / Close BGT. Online installation.
where uv.exe >nul 2>nul
if errorlevel 1 (
    choice /C YN /M "Installer uv via WinGet ? / Install uv via WinGet?"
    if errorlevel 2 exit /b 1
    winget install --id=astral-sh.uv -e
    echo Relancez Install.cmd. Si besoin / Run Install.cmd again. More help https://docs.astral.sh/uv/
    pause
    exit /b
)
echo 1  Auto - garde PyTorch existant, sinon CPU / keep existing PyTorch, otherwise CPU
echo 2  NVIDIA CUDA 12.8
echo 3  AMD ROCm 7.2.1
echo 4  CPU
choice /C 1234 /M "Moteur / Engine"
if errorlevel 4 (set "engine=CPU") else if errorlevel 3 (set "engine=ROCm") else if errorlevel 2 (set "engine=CUDA") else (set "engine=Auto")
echo M2M100 ~1.94 GB. Qwen3 ~8 GB. Prevoir / allow 25 GB+.
choice /C YN /M "Inclure Qwen3 pour Comedie et reformulation ? / Include Qwen3 for Comedy and rewriting?"
set "extra="
if not errorlevel 2 set "extra=-WithQwen"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\setup.ps1" -Engine %engine% %extra%
if errorlevel 1 (
    echo Echec. Consultez le message ci-dessus. / Setup failed. See above.
    pause
    exit /b 1
)
pause
