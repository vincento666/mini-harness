@echo off
rem mini-harness 便携包（Windows）：按 pidfile 停止，清理 pidfile 与残留端口。
rem 没在跑时也返回 0（幂等）。
setlocal EnableExtensions EnableDelayedExpansion
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
if not defined MINIHNS_HOST_PORT set "MINIHNS_HOST_PORT=19410"
if not defined MINIHNS_WEB_PORT set "MINIHNS_WEB_PORT=19420"

for %%n in (web host) do (
    if exist "%ROOT%\run\%%n.pid" (
        set /p PID=<"%ROOT%\run\%%n.pid"
        powershell -NoProfile -Command "Stop-Process -Id !PID! -ErrorAction SilentlyContinue; Start-Sleep -Seconds 1; Stop-Process -Id !PID! -Force -ErrorAction SilentlyContinue"
        del /q "%ROOT%\run\%%n.pid" >nul 2>nul
        echo 已停止 %%n（pid !PID!）。
    )
)

rem 残留端口：只清理本包独占的这两个端口。
for %%p in (%MINIHNS_WEB_PORT% %MINIHNS_HOST_PORT%) do (
    powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort %%p -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"
)
echo mini-harness 已停止。
exit /b 0
