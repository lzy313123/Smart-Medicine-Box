@echo off
set MSYSTEM=
set MSYS=
set BASH=
set SHELL=

set IDF_PATH=D:\Espressif\frameworks\esp-idf-v5.5.4
set IDF_TOOLS_PATH=D:\Espressif
set IDF_PYTHON_ENV_PATH=D:\Espressif\python_env\idf5.5_py3.11_env
set CMAKE_GENERATOR=Ninja

for /f "delims=" %%a in ('dir /b /ad /on %IDF_TOOLS_PATH%\tools\riscv32-esp-elf\') do set RISCV_TC=%IDF_TOOLS_PATH%\tools\riscv32-esp-elf\%%a\riscv32-esp-elf\bin

set PATH=%IDF_PYTHON_ENV_PATH%\Scripts;%IDF_TOOLS_PATH%\tools\ninja\1.12.1;%IDF_TOOLS_PATH%\tools\cmake\3.30.2\bin;%RISCV_TC%;%IDF_PATH%\tools;C:\Windows\system32;C:\Windows;%IDF_TOOLS_PATH%\tools\esp32ulp-elf\2.38_20240113\esp32ulp-elf\bin

cd /d C:\Users\33179\esp\dvp_dsi_example
echo [EXAMPLE] Building DVP DSI example... > C:\Users\33179\Desktop\build_example_log.txt
python.exe %IDF_PATH%\tools\idf.py --preview set-target esp32p4 >> C:\Users\33179\Desktop\build_example_log.txt 2>&1
python.exe %IDF_PATH%\tools\idf.py build >> C:\Users\33179\Desktop\build_example_log.txt 2>&1
echo Exit: %ERRORLEVEL% >> C:\Users\33179\Desktop\build_example_log.txt
