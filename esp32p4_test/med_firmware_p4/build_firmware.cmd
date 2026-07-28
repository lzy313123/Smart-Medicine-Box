@echo on
set MSYSTEM=
set MSYS=
set BASH=
set SHELL=

:: ESP-IDF v5.5.4 环境
set IDF_PATH=D:\Espressif\frameworks\esp-idf-v5.5.4
set IDF_TOOLS_PATH=D:\Espressif
set PYTHONNOUSERSITE=True

:: Python
set PYTHONDIR=D:\Espressif\python_env\idf5.5_py3.11_env\Scripts

:: 工具
set TOOLS=%IDF_TOOLS_PATH%\tools
set NINJA=%TOOLS%\ninja\1.12.1
set CMAKE=%TOOLS%\cmake\3.30.2\bin
set RISCV_TC=%TOOLS%\riscv32-esp-elf\esp-14.2.0_20260121\riscv32-esp-elf\bin
set GITDIR=C:\Users\33179\AppData\Local\Programs\Git\bin

:: PATH
set PATH=%PYTHONDIR%;%NINJA%;%CMAKE%;%RISCV_TC%;%GITDIR%;%SYSTEMROOT%\system32;%SYSTEMROOT%

cd /d C:\Users\33179\Desktop\物联网\esp32p4_test\med_firmware_p4

echo ======== START BUILD ========
echo IDF_PATH=%IDF_PATH%

:: Clean
echo [1/4] Cleaning...
if exist build rmdir /s /q build
if exist sdkconfig del /f /q sdkconfig
if exist sdkconfig.defaults.del target 2>nul

:: set-target
echo [2/4] set-target esp32p4...
python -m idf_py --preview set-target esp32p4
if %ERRORLEVEL% neq 0 (
    echo set-target FAILED
    python %IDF_PATH%\tools\idf.py --preview set-target esp32p4
)
if %ERRORLEVEL% neq 0 goto :error

:: Build
echo [3/4] Building...
python -m idf_py build
if %ERRORLEVEL% neq 0 (
    echo idf_py failed, trying idf.py directly
    python %IDF_PATH%\tools\idf.py build
)
if %ERRORLEVEL% neq 0 goto :error

echo [4/4] ======== BUILD SUCCESS ========
dir build\*.bin 2>nul
goto :end

:error
echo ======== BUILD FAILED (code %ERRORLEVEL%) ========
:end
pause
