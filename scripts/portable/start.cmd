@echo off
rem mini-harness 便携包（Windows）：启动 host 与 web 两个独立进程。
rem 与 Unix 的 start.sh 同一套职责：生成令牌、只绑 127.0.0.1、写 pidfile、轮询健康检查。
setlocal EnableExtensions EnableDelayedExpansion
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "PYTHON_BIN=%ROOT%\runtime\python.exe"
if not exist "%PYTHON_BIN%" (
    echo 错误：包内缺少 runtime\python.exe
    exit /b 1
)
if not defined MINIHNS_HOST_PORT set "MINIHNS_HOST_PORT=19410"
if not defined MINIHNS_WEB_PORT set "MINIHNS_WEB_PORT=19420"
set "BIND_HOST=127.0.0.1"
set "PYTHONPATH=%ROOT%\runtime\Lib\site-packages"
rem 会话与 workspace 的落点：桌面壳用 MINIHNS_HOME 指到用户主目录；没给时仍落包内 data\。
if not defined MINIHNS_HOME set "MINIHNS_HOME=%ROOT%\data"
if not exist "%ROOT%\config" mkdir "%ROOT%\config"
if not exist "%ROOT%\run" mkdir "%ROOT%\run"
if not exist "%MINIHNS_HOME%" mkdir "%MINIHNS_HOME%"

if not exist "%ROOT%\config\web-token" (
    "%PYTHON_BIN%" -c "import secrets; print(secrets.token_urlsafe(32))" > "%ROOT%\config\web-token"
    icacls "%ROOT%\config\web-token" /inheritance:r /grant:r "%USERNAME%:F" >nul
)
if not exist "%ROOT%\config\host-token" (
    "%PYTHON_BIN%" -c "import secrets; print(secrets.token_urlsafe(32))" > "%ROOT%\config\host-token"
    icacls "%ROOT%\config\host-token" /inheritance:r /grant:r "%USERNAME%:F" >nul
)
set /p WEB_TOKEN=<"%ROOT%\config\web-token"
set /p HOST_TOKEN=<"%ROOT%\config\host-token"

rem 幂等：pidfile 都在且健康就只提示。
if exist "%ROOT%\run\web.pid" if exist "%ROOT%\run\host.pid" (
    powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -Headers @{Authorization='Bearer %WEB_TOKEN%'} 'http://%BIND_HOST%:%WEB_PORT%/api/health'; exit 0 } catch { exit 1 }"
    if !errorlevel! equ 0 (
        echo mini-harness 已在运行：http://%BIND_HOST%:%WEB_PORT%
        echo 带令牌直达：http://%BIND_HOST%:%WEB_PORT%/#token=%WEB_TOKEN%
        exit /b 0
    )
)

where pwsh >nul 2>nul && set "PS=pwsh" || set "PS=powershell"
rem 桌面壳的「完全访问」要靠 /health.capabilities 事前判断是否可选；许可只由启动方显式给，
rem 所以这里如实下发两个服务器级开关。宿主仍只绑 127.0.0.1，不触发远程可达的禁令。
%PS% -NoProfile -ExecutionPolicy Bypass -Command ^
  "$env:MINIHNS_HOST_TOKEN='%HOST_TOKEN%'; $env:MINIHNS_HOME='%MINIHNS_HOME%';" ^
  "$p = Start-Process -FilePath '%PYTHON_BIN%' -ArgumentList '-m','mini_harness.cli.main','host','--http','--host','%BIND_HOST%','--port','%MINIHNS_HOST_PORT%','--allow-danger-full-access','--allow-auto-approval','--session-dir','%MINIHNS_HOME%\sessions' -RedirectStandardOutput '%ROOT%\run\host.log' -RedirectStandardError '%ROOT%\run\host.err.log' -WindowStyle Hidden -PassThru;" ^
  "Set-Content -Path '%ROOT%\run\host.pid' -Value $p.Id"
%PS% -NoProfile -ExecutionPolicy Bypass -Command ^
  "$env:MINIHNS_WEB_TOKEN='%WEB_TOKEN%'; $env:MINIHNS_HOST_TOKEN='%HOST_TOKEN%'; $env:MINIHNS_HOME='%MINIHNS_HOME%';" ^
  "$p = Start-Process -FilePath '%PYTHON_BIN%' -ArgumentList '-m','mini_harness.cli.main','web','--host','%BIND_HOST%','--port','%MINIHNS_WEB_PORT%','--upstream','http://%BIND_HOST%:%MINIHNS_HOST_PORT%','--static-dir','%ROOT%\ui' -RedirectStandardOutput '%ROOT%\run\web.log' -RedirectStandardError '%ROOT%\run\web.err.log' -WindowStyle Hidden -PassThru;" ^
  "Set-Content -Path '%ROOT%\run\web.pid' -Value $p.Id"

rem 轮询 /api/health 直到 200（最多约 60s）。
for /l %%i in (1,1,60) do (
    powershell -NoProfile -Command "try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 -Headers @{Authorization='Bearer %WEB_TOKEN%'} 'http://%BIND_HOST%:%MINIHNS_WEB_PORT%/api/health' | Out-Null; exit 0 } catch { exit 1 }"
    if !errorlevel! equ 0 (
        echo mini-harness 已就绪：http://%BIND_HOST%:%MINIHNS_WEB_PORT%
        echo 带令牌直达：http://%BIND_HOST%:%MINIHNS_WEB_PORT%/#token=%WEB_TOKEN%
        exit /b 0
    )
    ping -n 2 127.0.0.1 >nul
)
echo 启动失败（60s 内健康检查未到 200），见 run\host.err.log / run\web.err.log
call "%ROOT%\stop.cmd"
exit /b 1
