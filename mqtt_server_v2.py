#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MQTT 服务端 v2 - 支持 ESP32 拍照上传（JPEG 二进制）与文本 OCR 两种模式
"""
import json, os, time, uuid, threading
from datetime import datetime
import pymysql
from paho.mqtt import client as mqtt_client

# ===================== 配置 =====================
DB_CFG = {"host": "127.0.0.1", "user": "root", "password": "Root@123456",
          "database": "medicine_db", "charset": "utf8mb4"}
BROKER, PORT = "127.0.0.1", 1883
MQTT_USER, MQTT_PWD = "esp_server", "MQTT@123456"

DEVICE_ID = "med-device-001"
TOPIC_UP_OCR    = f"med/{DEVICE_ID}/ocr/up/text"
TOPIC_UP_HEALTH = f"med/{DEVICE_ID}/data/up/health"
TOPIC_DOWN_TTS  = f"med/{DEVICE_ID}/voice/down/tts"

IMG_SAVE_DIR = os.path.expanduser("~/mqtt_upload_img")
os.makedirs(IMG_SAVE_DIR, exist_ok=True)
JPEG_HEADER = b'\xff\xd8\xff'
last_notice_minute = ""

# ===================== 数据库 =====================
def get_db_conn():
    return pymysql.connect(**DB_CFG)

def add_medicine(med_info):
    conn = get_db_conn(); cur = conn.cursor()
    sql = """INSERT INTO medicines(name,specification,dosage,shelf_life,contraindications,
indication,adverse_reactions,ingredients,manufacturer,official_manual,similar_medicine)
VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"""
    cur.execute(sql, (med_info.get("name",""), med_info.get("specification",""),
        med_info.get("dosage",""), med_info.get("shelf_life",""),
        med_info.get("contraindications",""), med_info.get("indication",""),
        med_info.get("adverse_reactions",""), med_info.get("ingredients",""),
        med_info.get("manufacturer",""), med_info.get("official_manual",""),
        med_info.get("similar_medicine","")))
    conn.commit(); mid = cur.lastrowid
    cur.close(); conn.close()
    print(f"[DB] 入库 ID={mid} | {med_info.get('name','')}")
    return mid

# ===================== 流水线 =====================
def process_image_pipeline(img_path, mqtt_client):
    print(f"\n{'='*60}\n[流水线] 处理: {img_path}\n{'='*60}")
    from ocr import ocr_medicine_box
    ocr_text = ocr_medicine_box(image_path=img_path)
    if not ocr_text:
        print("[流水线] OCR 失败")
        send_tts_msg(mqtt_client, "图片识别失败，请重新拍摄")
        return None
    print(f"[流水线] OCR 成功 ({len(ocr_text)} 字符)")

    from qianfan_extract import extract_medicine_info, get_similar_medicine
    med_info = extract_medicine_info(ocr_text)
    if not med_info:
        print("[流水线] 提取失败")
        send_tts_msg(mqtt_client, "药品信息解析失败")
        return None
    print(f"[流水线] 识别: {med_info.get('name','未知')}")

    med_info["similar_medicine"] = get_similar_medicine(med_info["name"])
    med_info["official_manual"] = ""
    med_id = add_medicine(med_info)

    name = med_info.get("name","未知药品")
    dosage = med_info.get("dosage","")
    tts = f"已识别药品{name}，用法用量：{dosage}，请按时取药服用。" if dosage else f"已识别药品{name}，请按时取药服用。"
    send_tts_msg(mqtt_client, tts)
    return {"med_info": med_info, "med_id": med_id, "ocr_text": ocr_text}

# ===================== 工具 =====================
def is_jpeg_data(payload):
    return len(payload) > 4 and payload[:3] == JPEG_HEADER

def save_jpeg_to_file(payload):
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    uid = str(uuid.uuid4())[:8]
    fpath = os.path.join(IMG_SAVE_DIR, f"esp32_capture_{ts}_{uid}.jpg")
    with open(fpath, "wb") as f:
        f.write(payload)
    print(f"[存储] JPEG 已保存: {fpath} ({len(payload)} 字节)")
    return fpath

def send_tts_msg(client, voice_text):
    payload = {"deviceId": DEVICE_ID, "msgType": "tts_play",
               "timestamp": int(time.time()*1000), "data": {"voiceText": voice_text}}
    msg = json.dumps(payload, ensure_ascii=False)
    res = client.publish(TOPIC_DOWN_TTS, msg, qos=1)
    if res[0] == 0:
        print(f"[TTS] 已下发: {voice_text}")
    else:
        print("[TTS] 下发失败")

def handle_ocr_text(client, d):
    ocr_text = d.get("data", {}).get("ocrRawText", "")
    if not ocr_text: return
    from qianfan_extract import extract_medicine_info, get_similar_medicine
    med_info = extract_medicine_info(ocr_text)
    if not med_info: return
    med_info["similar_medicine"] = get_similar_medicine(med_info["name"])
    med_info["official_manual"] = ""
    add_medicine(med_info)
    send_tts_msg(client, f"识别到药品：{med_info.get('name','未知')}")

def handle_health_data(client, d):
    data = d.get("data", {})
    uid = data.get("userId")
    if uid:
        from db import add_health_data
        add_health_data(uid, data.get("bloodPressure"), data.get("heartRate"), data.get("bloodSugar"))

# ===================== 定时提醒 =====================
def remind_loop(client):
    global last_notice_minute
    while True:
        now = datetime.now(); curr = now.strftime("%H:%M")
        try:
            conn = get_db_conn(); cur = conn.cursor()
            cur.execute("""SELECT s.user_id, m.name FROM user_med_schedule s
                LEFT JOIN medicines m ON s.medicine_id = m.id WHERE LEFT(s.remind_time,5)=%s""", (curr,))
            rows = cur.fetchall()
            if rows and curr != last_notice_minute:
                for _, drug_name in rows:
                    send_tts_msg(client, f"现在是服药时间，请服用 {drug_name}")
                last_notice_minute = curr
            cur.close(); conn.close()
        except Exception as e:
            print(f"[提醒] {e}")
        time.sleep(30)

# ===================== MQTT =====================
def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("[MQTT] 连接 EMQX 成功")
        client.subscribe(TOPIC_UP_OCR, qos=1)
        client.subscribe(TOPIC_UP_HEALTH, qos=1)
        threading.Thread(target=remind_loop, args=(client,), daemon=True).start()
    else:
        print(f"[MQTT] 连接失败: {rc}")

def on_message(client, userdata, msg):
    payload = msg.payload
    print(f"\n[MQTT] 收到 | 主题: {msg.topic} | 大小: {len(payload)} 字节")
    try:
        if is_jpeg_data(payload):
            print("[MQTT] -> JPEG 图片")
            process_image_pipeline(save_jpeg_to_file(payload), client)
            return
        try:
            d = json.loads(payload.decode("utf-8"))
        except Exception:
            print("[MQTT] 非 JPEG 也非 JSON，丢弃")
            return
        mt = d.get("msgType","")
        print(f"[MQTT] -> JSON: {mt}")
        if mt == "ocr_text_upload":
            handle_ocr_text(client, d)
        elif mt == "health_record_upload":
            handle_health_data(client, d)
    except Exception as e:
        print(f"[MQTT] 异常: {e}")
        import traceback; traceback.print_exc()

def main():
    print("="*50)
    print("  智能药盒 MQTT 服务端 v2.0")
    print(f"  设备: {DEVICE_ID}  图片目录: {IMG_SAVE_DIR}")
    print("="*50)
    client = mqtt_client.Client(client_id="med_backend_server",
        callback_api_version=mqtt_client.CallbackAPIVersion.VERSION2)
    client.username_pw_set(MQTT_USER, MQTT_PWD)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER, PORT)
    print("[启动] 等待 ESP32 消息...")
    client.loop_forever()

if __name__ == "__main__":
    main()
