import json
import time
import threading
from datetime import datetime
import pymysql
from paho.mqtt import client as mqtt_client
from mqtt_config import *
from db import add_health_data

# ===================== DB 配置（改成你自己的） =====================
DB_CFG = {
    "host": "127.0.0.1",
    "user": "root",
    "password": "Root@123456",
    "database": "medicine_db",
    "charset": "utf8mb4"
}

# ===================== MQTT 连接配置 =====================
BROKER = "127.0.0.1"
PORT = 1883
MQTT_USER = "esp_server"
MQTT_PWD = "MQTT@123456"

# 主题（与协议文档严格统一）
TOPIC_UP_OCR = "med/device01/ocr/up/text"
TOPIC_UP_HEALTH = "med/device01/data/up/health"
TOPIC_DOWN_TTS = "med/device01/voice/down/tts"

def med_remind_loop(mqtt_client):
    """后台线程：定时服药提醒"""
    while True:
        now = datetime.now()
        curr_hhmm = now.strftime("%H:%M")
        print(f"【当前时分】{curr_hhmm}")
        try:
            conn = pymysql.connect(**DB_CFG)
            cur = conn.cursor()
            # 截取时间前5位 HH:MM 匹配
            sql = """
                SELECT s.user_id, m.name
                FROM user_med_schedule s
                LEFT JOIN medicines m ON s.medicine_id = m.id
                WHERE LEFT(s.remind_time, 5) = %s
            """
            cur.execute(sql, (curr_hhmm,))
            rows = cur.fetchall()
            print(f"【匹配到数据】{rows}")

            for row in rows:
                user_id, drug_name = row
                voice_text = f"现在是服药时间，请取药：{drug_name}"
                send_tts_msg(mqtt_client, voice_text)

            cur.close()
            conn.close()
        except Exception as e:
            print(f"【异常】{e}")
        time.sleep(5)
        
def connect_mqtt():
    """连接MQTT Broker"""
    client = mqtt_client.Client(
        client_id="backend_server",
        callback_api_version=mqtt_client.CallbackAPIVersion.VERSION2
    )
    client.username_pw_set(MQTT_USER, MQTT_PWD)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER, PORT)
    return client

def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("✅ 后端MQTT连接EMQX成功，开始监听消息...")
        # 订阅上行主题
        client.subscribe(TOPIC_UP_OCR, qos=1)
        client.subscribe(TOPIC_UP_HEALTH, qos=1)
        # 启动定时服药提醒后台线程
        threading.Thread(target=med_remind_loop, args=(client,), daemon=True).start()
    else:
        print(f"❌ MQTT连接失败，错误码：{rc}")

def send_tts_msg(client, voice_text):
    """封装并下发TTS语音播报消息"""
    payload = {
        "deviceId": "device01",
        "msgType": "tts_play",
        "timestamp": int(time.time() * 1000),
        "data": {
            "voiceText": voice_text
        }
    }
    # 发布消息，QoS=1
    res = client.publish(TOPIC_DOWN_TTS, json.dumps(payload), qos=1)
    if res[0] == 0:
        print(f"✅ 已下发播报文本：{voice_text}")
    else:
        print("❌ 语音消息下发失败")

def on_message(client, userdata, msg):
    """接收硬件上行消息"""
    print(f"\n📩 收到消息 | 主题：{msg.topic}")
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        print(f"消息内容：{json.dumps(payload, ensure_ascii=False)}")
        msg_type = payload.get("msgType")
        data = payload.get("data", {})

        # 1. 处理OCR识药消息
        if msg_type == "ocr_text_upload":
            ocr_text = data.get("ocrRawText", "")
            if not ocr_text:
                return
            # 调用你的大模型解析药品信息
            from api import extract_medicine_info, get_similar_medicine
            med_info = extract_medicine_info(ocr_text)
            if not med_info:
                return
            med_info["similar_medicine"] = get_similar_medicine(med_info["name"])
            med_info["official_manual"] = ""

            # 写入数据库
            from db import add_medicine
            med_id = add_medicine(med_info)

            # ========== 核心：组装取药播报文案 ==========
            name = med_info["name"]
            dosage = med_info["dosage"]
            tts_content = f"已识别药品{name}，用法用量：{dosage}，请按时取药服用。"
            # 下发语音播报
            send_tts_msg(client, tts_content)

        # 2. 处理健康数据消息
        elif msg_type == "health_record_upload":
            user_id = data.get("userId")
            bp = data.get("bloodPressure")
            hr = data.get("heartRate")
            bs = data.get("bloodSugar")
            if user_id:
                add_health_data(user_id, bp, hr, bs)
                print("✅ 健康数据已写入数据库")

    except Exception as e:
        print(f"❌ 消息解析异常：{e}")

if __name__ == "__main__":
    client = connect_mqtt()
    client.loop_forever()