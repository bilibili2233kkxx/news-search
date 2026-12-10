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
uv run --no-sync python -m backend.brief --score %*
if errorlevel 1 goto failed

echo.
echo Scoring complete. Refresh http://127.0.0.1:8000 in your browser.
if not defined NEWS_NONINTERACTIVE pause
popd
exit /b 0

:failed
echo.
echo Could not generate the selected brief. Any previously published issue is unchanged.
echo Check the error above and make sure the configured model endpoint is reachable.
if not defined NEWS_NONINTERACTIVE pause
popd
exit /b 1
