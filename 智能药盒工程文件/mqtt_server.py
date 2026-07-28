# mqtt_server.py
import json
from paho.mqtt import client as mqtt_client
from mqtt_config import *
from db import add_health_data

def connect_mqtt():
    # 正确构造Client，VERSION2回调
    client = mqtt_client.Client(
        client_id="backend_server",
        callback_api_version=mqtt_client.CallbackAPIVersion.VERSION2
    )
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_BROKER, MQTT_PORT)
    return client

def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("✅ 后端MQTT服务连接成功，开始监听消息...")
        client.subscribe(TOPIC_HEALTH_UP, qos=2)
        client.subscribe(TOPIC_OCR_UP, qos=1)
    else:
        print(f"❌ MQTT连接失败，错误码：{rc}")

def on_message(client, userdata, msg):
    print(f"\n📩 收到消息 | 主题：{msg.topic}")
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        print(f"消息内容：{json.dumps(payload, ensure_ascii=False)}")
        msg_type = payload.get("msgType")
        data = payload.get("data", {})

        if msg_type == "health_record_upload":
            user_id = data.get("userId")
            bp = data.get("bloodPressure")
            hr = data.get("heartRate")
            bs = data.get("bloodSugar")
            if user_id:
                add_health_data(user_id, bp, hr, bs)
                print("✅ 健康数据已写入数据库 health_data 表")

        elif msg_type == "ocr_text_upload":
            ocr_raw = data.get("ocrRawText")
            print(f"📝 收到OCR文本：{ocr_raw}，可调用api.py解析药品信息")

    except Exception as e:
        print(f"❌ 消息解析异常：{e}")

if __name__ == "__main__":
    client = connect_mqtt()
    client.loop_forever()