@echo off
set IDF_PATH=D:\Espressif1\frameworks\esp-idf-v5.3.5
set IDF_TOOLS_PATH=D:\Espressif1
set IDF_PYTHON_ENV_PATH=D:\Espressif1\python_env\idf5.3_py3.13_env
set CMAKE_GENERATOR=Ninja

set RISCV_TC=%IDF_TOOLS_PATH%\tools\riscv32-esp-elf\esp-13.2.0_20250707\riscv32-esp-elf\bin
set XTENSA_TC=%IDF_TOOLS_PATH%\tools\xtensa-esp-elf\esp-13.2.0_20250707\xtensa-esp-elf\bin
set PATH=%IDF_PYTHON_ENV_PATH%\Scripts;%IDF_TOOLS_PATH%\tools\ninja\1.12.1;%IDF_TOOLS_PATH%\tools\cmake\3.30.2\bin;%RISCV_TC%;%XTENSA_TC%;%IDF_TOOLS_PATH%\tools\esp32ulp-elf\2.38_20240113\esp32ulp-elf\bin;%IDF_PATH%\tools;C:\Windows\system32;C:\Windows

cd /d C:\Users\33179\Desktop\mqtt_tcp_build
echo [MQTT] Building with MQTT credentials... > C:\Users\33179\Desktop\mqtt_build_log.txt
%IDF_PYTHON_ENV_PATH%\Scripts\python.exe %IDF_PATH%\tools\idf.py clean >> C:\Users\33179\Desktop\mqtt_build_log.txt 2>&1
%IDF_PYTHON_ENV_PATH%\Scripts\python.exe %IDF_PATH%\tools\idf.py set-target esp32p4 -DOVERRIDE_DEFAULT_SDKCONFIG=1 >> C:\Users\33179\Desktop\mqtt_build_log.txt 2>&1
%IDF_PYTHON_ENV_PATH%\Scripts\python.exe %IDF_PATH%\tools\idf.py build >> C:\Users\33179\Desktop\mqtt_build_log.txt 2>&1
echo Exit: %ERRORLEVEL% >> C:\Users\33179\Desktop\mqtt_build_log.txt
