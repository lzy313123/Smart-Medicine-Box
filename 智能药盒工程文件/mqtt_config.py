MQTT_BROKER = "127.0.0.1"
#替换为云服务器公网IP
MQTT_PORT = 1883
# 匿名连接，注释账号密码
# MQTT_USER = "mqtt_user"
# MQTT_PWD = "123456"
DEVICE_ID = "med-device-001"

TOPIC_HEALTH_UP = f"med/{DEVICE_ID}/data/up/record"
TOPIC_OCR_UP = f"med/{DEVICE_ID}/ocr/up/text"
TOPIC_TTS_DOWN = f"med/{DEVICE_ID}/voice/down/tts"

#ESP32 和电脑连同一个 WiFi，Broker 地址改为
#MQTT_BROKER = "10.150.198.220"
#MQTT_PORT = 1883