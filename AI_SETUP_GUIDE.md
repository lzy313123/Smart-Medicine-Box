# ESP32-P4 Smart Medicine Box - AI Setup Guide

Give this file + the source code zip to any Claude instance. It can reproduce the entire project.

## What this project does

ESP32-P4 takes photo → MQTT to cloud server → OCR + AI extract medicine info → MySQL → TTS reply

## Files included

```
mqtt_tcp_p4.zip
├── CMakeLists.txt              # IDF project definition
├── sdkconfig.defaults          # Default config (WiFi SSID/pass, PSRAM, chip rev)
├── main/
│   ├── CMakeLists.txt          # Component registration
│   ├── app_main.c              # MAIN FIRMWARE - WiFi + MQTT + Camera + JPEG
│   └── idf_component.yml       # Dependencies (esp_wifi_remote, esp_cam_sensor, esp_video)
├── build_v535.bat              # Build script (IDF v5.3.5)
├── flash_v535.bat              # Flash script
└── build_log.txt               # Previous build log for reference
```

## Hardware

- **Board**: ESP32-P4-Function-EV-Board v1.5.2 (3 USB ports, RJ45 Ethernet)
- **WiFi coprocessor**: ESP32-C6 (connected via SDIO)
- **Camera**: SC2336 MIPI-CSI 2MP sensor (built-in on v1.5 board)
- **C6 firmware**: MUST be upgraded from v0.0.6 (factory) to v2.12.11 (see OTA section)
- **Chip revision**: ESP32-P4 ECO2 (v1.3) — older rev, needs `CONFIG_ESP32P4_REV_MIN_100=y`
- **USB**: Built-in USB Serial/JTAG (VID=303a PID=1001), shows as COM port
- **Connection**: USB-C data cable to PC

## Software environment (Windows)

**CRITICAL**: All ESP-IDF commands MUST run in ESP-IDF PowerShell or CMD, NOT Git Bash.

### Two IDF installations exist on the development PC:
- `D:\Espressif1\` — IDF v5.3.5 with tools (works with ECO2 chip)
- `D:\Espressif\` — IDF v5.5.4 (too new, doesn't support ECO2 chip)

ALWAYS use v5.3.5 (`D:\Espressif1\`).

### Environment variables needed when compiling:
```
CCACHE_DISABLE=1          # ccache conflicts on Chinese Windows
PYTHONUTF8=1              # Fix GBK encoding errors
ESP_IDF_VERSION=5.3       # CRITICAL: fixes esp_wifi_remote Kconfig loading
ESP_ROM_ELF_DIR=D:\Espressif1\tools\esp-rom-elfs\20241011  # Fixes bootloader build
```

## Build steps

```powershell
# 1. Open ESP-IDF 5.3 PowerShell
# 2. Set environment
$env:CCACHE_DISABLE="1"
$env:PYTHONUTF8="1"  
$env:ESP_IDF_VERSION="5.3"

# 3. Navigate to project (MUST be ASCII-only path, no Chinese chars!)
cd C:\Users\33179\Desktop\mqtt_tcp_p4

# 4. Set target (--preview needed for P4 in v5.3.5)
idf.py --preview set-target esp32p4

# 5. Configure WiFi (edit sdkconfig.defaults first)
#    Change CONFIG_EXAMPLE_WIFI_SSID and CONFIG_EXAMPLE_WIFI_PASSWORD

# 6. Build
idf.py build
```

## Flash steps

```powershell
# 1. Flash to COM port (check device manager for correct port)
idf.py -p COM5 flash

# If chip revision error:
# Bootloader was compiled for v3.1+ but chip is v1.3 (ECO2)
# Solution: esptool --force
python $env:IDF_PATH\components\esptool_py\esptool\esptool.py --chip esp32p4 -p COM5 -b 460800 --before=default_reset --after=hard_reset write_flash --force --flash_mode dio --flash_freq 80m --flash_size 2MB 0x2000 build/bootloader/bootloader.bin 0x10000 build/mqtt_tcp.bin 0x8000 build/partition_table/partition-table.bin
```

## Monitor serial output

```powershell
# Using Python (pyserial is in IDF Python env)
D:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe -m serial.tools.miniterm COM5 460800

# Or via IDF
idf.py -p COM5 monitor
```

## C6 firmware OTA update (CRITICAL - do this first if WiFi doesn't work)

The ESP32-C6 ships with firmware v0.0.6 (too old). It MUST be upgraded to v2.12.11.

The OTA project is at `C:\Users\33179\Desktop\c6_ota_update\`. Build and flash it:

```powershell
cd C:\Users\33179\Desktop\c6_ota_update
$env:CCACHE_DISABLE="1"
$env:PYTHONUTF8="1"
$env:ESP_IDF_VERSION="5.3"
idf.py --preview set-target esp32p4
idf.py build
idf.py -p COM5 flash
```

Wait for the P4 to boot. The OTA firmware automatically pushes new C6 firmware via SDIO.
Expected output: `Partition OTA completed successfully - Sent 1211136 bytes`, then `Slave firmware version: 2.12.11`

## Server info

| Field | Value |
|-------|-------|
| IP | 81.71.46.10 |
| User | ubuntu |
| Password | 123456SCU |
| Photo dir | ~/mqtt_upload_img/ |
| MQTT broker | 81.71.46.10:1883 |
| MQTT user | esp_server |
| MQTT pass | MQTT@123456 |
| OCR topic | med/med-device-001/ocr/up/text |
| TTS topic | med/med-device-001/voice/down/tts |

## WiFi credentials (change these for different network)

In `main/app_main.c`:
```c
#define WIFI_SSID           "p4wifi"     // ← CHANGE THIS
#define WIFI_PASS           ">1y88Q18"   // ← CHANGE THIS
```

Also in `sdkconfig.defaults`:
```
CONFIG_EXAMPLE_WIFI_SSID="p4wifi"
CONFIG_EXAMPLE_WIFI_PASSWORD=">1y88Q18"
```

## Known issues

### 1. Camera color is wrong (green/pink)
SC2336 outputs RAW10 Bayer. ISP color calibration isn't complete in `esp_video` v0.2.0.
**Workaround**: Use grayscale mode (`V4L2_PIX_FMT_SBGGR8` + `JPEG_ENCODE_IN_FORMAT_GRAY`) for readable text.

### 2. Chinese path encoding
Git Bash (MSYS2) breaks ESP-IDF. Always use ESP-IDF PowerShell/CMD.
If paths have Chinese characters, `cd` fails with "path not found".

### 3. COM port access denied
Previous process didn't release the port. Kill Python processes:
```
taskkill //F //IM python.exe
```

### 4. kconfgen UnicodeDecodeError
Set `PYTHONUTF8=1` before building.

### 5. Bootloader chip revision error
Set `CONFIG_ESP32P4_REV_MIN_100=y` in sdkconfig.defaults. Use IDF v5.3.5, not v5.5.4.

## File structure on disk

```
C:\Users\33179\Desktop\
├── mqtt_tcp_p4\                 # WORKING project (this is the one to use)
├── c6_ota_update\               # C6 firmware OTA updater
├── med_firmware_p4\             # Abandoned merged firmware (example_video_common issues)
├── build_v535.bat               # Build script for mqtt_tcp_p4
├── flash_v535.bat               # Flash script
├── flash_p4.bat                 # Direct esptool flash (with --force)
├── build_p4.bat                 # Build script (same as build_v535)
├── read_serial.py               # Python serial capture helper
│
├── 物联网\                         # Original Chinese-path project
│   ├── esp32p4_test\mqtt_tcp\    # Original mqtt_tcp example (Chinese path)
│   ├── esp32p4_test\capture_stream\  # Camera example (reference only)
│   ├── mqtt_server_v2.py         # Server-side MQTT receiver (runs on cloud)
│   ├── c6_slave_firmware.bin     # C6 network adapter firmware v2.12.11
│   └── 项目总结与后续计划.md      # Chinese project summary
│
└── 智能药盒操作手册.md            # Human-readable manual
```

## Quick start for a new PC

1. Install ESP-IDF v5.3.5 (offline installer from espressif.com)
2. Extract mqtt_tcp_p4.zip to `C:\Users\%USERNAME%\Desktop\mqtt_tcp_p4`
3. Edit WiFi credentials in `main/app_main.c` and `sdkconfig.defaults`
4. Open `ESP-IDF 5.3 PowerShell`
5. Run:
   ```powershell
   cd C:\Users\%USERNAME%\Desktop\mqtt_tcp_p4
   $env:CCACHE_DISABLE="1"
   $env:PYTHONUTF8="1"
   $env:ESP_IDF_VERSION="5.3"
   idf.py --preview set-target esp32p4
   idf.py build
   idf.py -p COM5 flash
   idf.py -p COM5 monitor
   ```
6. If C6 WiFi doesn't work, flash the OTA updater first (see C6 section above)
