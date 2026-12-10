@echo off
setlocal
pushd "%~dp0" || exit /b 1

where uv.exe >nul 2>&1
if errorlevel 1 (
    echo uv was not found. Install uv and add it to PATH.
    goto failed
)

uv sync --locked
if errorlevel 1 goto failed
uv run --no-sync python -m backend.brief --media
if errorlevel 1 goto failed

echo.
echo RSS collection complete. Refresh the latest headlines at http://127.0.0.1:8000.
if not defined NEWS_NONINTERACTIVE pause
popd
exit /b 0

:failed
echo.
echo Could not collect RSS headlines. See the message above.
if not defined NEWS_NONINTERACTIVE pause
popd
exit /b 1
