# mqtt_config.py
# 云服务器【本机程序】使用本地回环
MQTT_BROKER = "127.0.0.1"
MQTT_PORT = 1883

MQTT_USER = "esp_server"
MQTT_PWD = "MQTT@123456"

DEVICE_ID = "med-device-001"
TOPIC_HEALTH_UP = f"med/{DEVICE_ID}/data/up/record"
TOPIC_OCR_UP = f"med/{DEVICE_ID}/ocr/up/text"
TOPIC_TTS_DOWN = f"med/{DEVICE_ID}/voice/down/tts"