# mock_watch.py
import json
import time
from paho.mqtt import client as mqtt_client
from mqtt_config import *

def connect_mqtt():
    cid = f"mock_watch_{int(time.time())}"
    client = mqtt_client.Client(
        client_id=cid,
        callback_api_version=mqtt_client.CallbackAPIVersion.VERSION2
    )
    # 匿名连接无需账号密码
    # client.username_pw_set(MQTT_USER, MQTT_PWD)
    client.connect(MQTT_BROKER, MQTT_PORT)
    return client

def publish_health():
    client = connect_mqtt()
    client.loop_start()

    print("===== 模拟智能手表 上报健康数据 =====")
    user_id = int(input("请输入数据库中已存在的用户ID："))
    bp = input("输入血压(例：120/80)：")
    hr = input("输入心率：")
    bs = input("输入血糖：")

    # 标准MQTT消息结构
    payload = {
        "deviceId": DEVICE_ID,
        "msgType": "health_record_upload",
        "timestamp": int(time.time() * 1000),
        "data": {
            "userId": user_id,
            "bloodPressure": bp,
            "heartRate": int(hr) if hr else None,
            "bloodSugar": float(bs) if bs else None
        }
    }

    res = client.publish(TOPIC_HEALTH_UP, json.dumps(payload), qos=2)
    if res[0] == 0:
        print(f"✅ 健康数据已发送至主题 {TOPIC_HEALTH_UP}")
    else:
        print("❌ 消息发送失败")

    time.sleep(1)
    client.loop_stop()
    client.disconnect()

if __name__ == "__main__":
    publish_health()