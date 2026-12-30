@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Never change directory. The current directory or --repo selects the checkout.
set "RHLOCAL=%USERPROFILE%\AppData\Local"
set "RHPY=%RHLOCAL%\RikkaHubSetup\ci-python\Scripts\python.exe"
set "RHTOOL=%~dp0verify.py"
if not exist "%RHTOOL%" set "RHTOOL=%USERPROFILE%\Projects\RikkaHub\tools\local\verify.py"
if not exist "%RHPY%" goto missing
if not exist "%RHTOOL%" goto missing
if not defined JAVA_HOME set "JAVA_HOME=%RHLOCAL%\Programs\Temurin21"
if not defined ANDROID_HOME if defined ANDROID_SDK_ROOT set "ANDROID_HOME=%ANDROID_SDK_ROOT%"
if not defined ANDROID_HOME set "ANDROID_HOME=%RHLOCAL%\Android\Sdk"
set "PATH=%RHLOCAL%\Programs\Node22;%RHLOCAL%\Programs\PortableGit\cmd;%RHLOCAL%\Programs\GitHubCLI\bin;%JAVA_HOME%\bin;%ANDROID_HOME%\platform-tools;%ANDROID_HOME%\cmdline-tools\latest\bin;%PATH%"
if /i "%~1"=="help" goto help
"%RHPY%" -B -X utf8 "%RHTOOL%" %*
exit /b %errorlevel%
:help
"%RHPY%" -B -X utf8 "%RHTOOL%" --help
exit /b %errorlevel%
:missing
echo Missing private Python environment or tools\local\verify.py. See docs\local-maintenance.md. 1>&2
exit /b 2
