# 智能药盒固件 - ESP32-P4 + C6( WiFi ) + DVP摄像头 + MQTT
#
# 功能: 拍照 → JPEG编码 → MQTT上传 → 云端OCR识别 → TTS播报
#
cmake_minimum_required(VERSION 3.16)

# 引用 capture_stream 的摄像头通用组件(example_video_common)
set(EXTRA_COMPONENT_DIRS
    "../capture_stream/components/example_video_common"
)

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(med_firmware_p4)
