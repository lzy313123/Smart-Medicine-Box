@echo off
set IDF_PATH=D:\Espressif\frameworks\esp-idf-v5.5.4
set IDF_TOOLS_PATH=D:\Espressif
set IDF_PYTHON_ENV_PATH=D:\Espressif\python_env\idf5.5_py3.11_env
set CMAKE_GENERATOR=Ninja
for /f "delims=" %%a in ('dir /b /ad /on %IDF_TOOLS_PATH%\tools\riscv32-esp-elf\') do set RISCV_TC=%IDF_TOOLS_PATH%\tools\riscv32-esp-elf\%%a\riscv32-esp-elf\bin
set PATH=%IDF_PYTHON_ENV_PATH%\Scripts;%IDF_TOOLS_PATH%\tools\ninja\1.12.1;%IDF_TOOLS_PATH%\tools\cmake\3.30.2\bin;%RISCV_TC%;%IDF_PATH%\tools;C:\Windows\system32;C:\Windows
cd /d C:\Users\33179\Desktop\mqtt_simple
echo [BUILD] Starting MQTT simple > C:\Users\33179\Desktop\mqtt_simple_log.txt
%IDF_PYTHON_ENV_PATH%\Scripts\python.exe %IDF_PATH%\tools\idf.py set-target esp32p4 >> C:\Users\33179\Desktop\mqtt_simple_log.txt 2>&1
%IDF_PYTHON_ENV_PATH%\Scripts\python.exe %IDF_PATH%\tools\idf.py build >> C:\Users\33179\Desktop\mqtt_simple_log.txt 2>&1
echo Exit: %ERRORLEVEL% >> C:\Users\33179\Desktop\mqtt_simple_log.txt
