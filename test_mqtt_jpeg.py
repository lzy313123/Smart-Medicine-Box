#!/usr/bin/env python3
"""模拟 ESP32 发布 JPEG 图片到 MQTT 的测试脚本"""
import paho.mqtt.client as mqtt_client

BROKER = "127.0.0.1"
PORT = 1883
MQTT_USER = "esp_server"
MQTT_PWD = "MQTT@123456"
TOPIC = "med/med-device-001/ocr/up/text"

img_path = "/home/ubuntu/picture/medicine_01.jpg"
with open(img_path, "rb") as f:
    img_data = f.read()

print("图片大小: %d 字节" % len(img_data))
print("JPEG 头部: %s" % img_data[:4].hex())

client = mqtt_client.Client(
    client_id="test_esp32_sim",
    callback_api_version=mqtt_client.CallbackAPIVersion.VERSION2
)
client.username_pw_set(MQTT_USER, MQTT_PWD)
client.connect(BROKER, PORT)
client.loop_start()

result = client.publish(TOPIC, img_data, qos=1)
print("发布结果: %s" % str(result))

import time
time.sleep(2)
client.loop_stop()
client.disconnect()
print("测试完成")
