import json
import time
import threading
from datetime import datetime
import pymysql
from paho.mqtt import client as mqtt_client

# ========== 配置区（务必修改为你自己的MySQL密码） ==========
DB_CFG = {
    "host": "127.0.0.1",
    "user": "root",
    "password": "Root@123456",
    "database": "medicine_db",
    "charset": "utf8mb4",
    "use_unicode": True
}

# MQTT 配置
BROKER = "127.0.0.1"
PORT = 1883
MQTT_USER = "esp_server"
MQTT_PWD = "MQTT@123456"

# 主题（仅保留药品识别上行、语音播报下行）
TOPIC_UP_OCR = "med/device01/ocr/up/text"
TOPIC_DOWN_TTS = "med/device01/voice/down/tts"

# 定时提醒防重复标记
last_notice_time = ""

# ========== 数据库工具函数 ==========
def get_db_conn():
    return pymysql.connect(**DB_CFG)

# 录入病人/用户信息
def add_patient(username, phone=None, age=None, gender=None):
    conn = get_db_conn()
    cur = conn.cursor()
    sql = "INSERT INTO users(username,phone,age,gender) VALUES(%s,%s,%s,%s)"
    cur.execute(sql, (username, phone, age, gender))
    conn.commit()
    uid = cur.lastrowid
    cur.close()
    conn.close()
    print(f"✅ 病人信息录入成功，用户ID：{uid}")
    return uid

# 录入药品信息
def add_medicine(med_info):
    conn = get_db_conn()
    cur = conn.cursor()
    sql = """
    INSERT INTO medicines(name, specification, dosage, shelf_life, contraindications,
    indication, adverse_reactions, ingredients, manufacturer, official_manual, similar_medicine)
    VALUES(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    cur.execute(sql, (
        med_info.get("name", ""),
        med_info.get("specification", ""),
        med_info.get("dosage", ""),
        med_info.get("shelf_life", ""),
        med_info.get("contraindications", ""),
        med_info.get("indication", ""),
        med_info.get("adverse_reactions", ""),
        med_info.get("ingredients", ""),
        med_info.get("manufacturer", ""),
        med_info.get("official_manual", ""),
        med_info.get("similar_medicine", "")
    ))
    conn.commit()
    mid = cur.lastrowid
    cur.close()
    conn.close()
    print(f"✅ 药品信息录入成功，药品ID：{mid}")
    return mid

# 设置服药提醒时间
def set_remind_time(user_id, medicine_id, remind_time):
    conn = get_db_conn()
    cur = conn.cursor()
    sql = "INSERT INTO user_med_schedule(user_id,medicine_id,remind_time,remark) VALUES(%s,%s,%s,%s)"
    cur.execute(sql, (user_id, medicine_id, remind_time, "定时服药提醒"))
    conn.commit()
    cur.close()
    conn.close()
    print(f"✅ 服药提醒时间 {remind_time} 设置完成")

# ========== 模拟AI解析OCR药品文本 ==========
def extract_medicine_info(ocr_text):
    return {
        "name": "阿莫西林胶囊",
        "specification": "0.25g×24粒",
        "dosage": "一次2粒，一日3次",
        "shelf_life": "24个月",
        "contraindications": "青霉素过敏者禁用",
        "indication": "呼吸道感染",
        "adverse_reactions": "偶见皮疹",
        "ingredients": "阿莫西林",
        "manufacturer": "石药集团"
    }

def get_similar_medicine(name):
    return "头孢克肟胶囊"

# ========== 下发语音播报消息 ==========
def send_tts_msg(client, voice_text):
    payload = {
        "deviceId": "device01",
        "msgType": "tts_play",
        "timestamp": int(time.time() * 1000),
        "data": {"voiceText": voice_text}
    }
    msg = json.dumps(payload, ensure_ascii=False)
    res = client.publish(TOPIC_DOWN_TTS, msg, qos=1)
    if res[0] == 0:
        print(f"🔊 语音播报下发：{voice_text}")
    else:
        print("❌ 语音下发失败")

# ========== 定时服药提醒线程 ==========
def remind_thread(client):
    global last_notice_time
    while True:
        now = datetime.now()
        curr_hhmm = now.strftime("%H:%M")
        try:
            conn = get_db_conn()
            cur = conn.cursor()
            sql = """
                SELECT s.user_id, m.name
                FROM user_med_schedule s
                LEFT JOIN medicines m ON s.medicine_id = m.id
                WHERE LEFT(s.remind_time, 5) = %s
            """
            cur.execute(sql, (curr_hhmm,))
            rows = cur.fetchall()

            if rows and curr_hhmm != last_notice_time:
                for _, drug_name in rows:
                    send_tts_msg(client, f"现在是服药时间，请服用 {drug_name}")
                last_notice_time = curr_hhmm

            cur.close()
            conn.close()
        except Exception as e:
            print(f"[提醒线程异常] {e}")
        time.sleep(60)

# ========== MQTT 回调函数 ==========
def on_connect(client, userdata, flags, rc, properties):
    if rc == 0:
        print("✅ MQTT 连接成功，开始监听药品识别消息")
        client.subscribe(TOPIC_UP_OCR, qos=1)
        # 启动定时提醒线程
        threading.Thread(target=remind_thread, args=(client,), daemon=True).start()
    else:
        print("❌ MQTT 连接失败")

def on_message(client, userdata, msg):
    print(f"\n📩 收到药品识别消息 | 主题：{msg.topic}")
    try:
        # 修复中文编码
        payload = json.loads(bytes(msg.payload).decode("utf-8"))
        print(f"原始识别内容：{payload}")
        msg_type = payload.get("msgType")
        data = payload.get("data", {})

        if msg_type == "ocr_text_upload":
            ocr_text = data.get("ocrRawText", "")
            if not ocr_text:
                return
            # AI解析药品
            med_info = extract_medicine_info(ocr_text)
            med_info["similar_medicine"] = get_similar_medicine(med_info["name"])
            # 药品入库
            add_medicine(med_info)
            # 即时语音播报
            tip = f"识别到药品：{med_info['name']}，{med_info['dosage']}"
            send_tts_msg(client, tip)
    except Exception as e:
        print(f"❌ 消息解析异常：{e}")

# ========== 主入口 ==========
def main():
    # 1. 交互式录入病人信息、设置提醒（演示用）
    print("===== 第一步：录入病人信息 =====")
    name = input("请输入病人姓名：")
    phone = input("请输入联系电话(可选，直接回车跳过)：") or None
    age = input("请输入年龄(可选，直接回车跳过)：") or None
    gender = input("请输入性别(可选，直接回车跳过)：") or None
    user_id = add_patient(name, phone, age, gender)

    print("\n===== 第二步：设置服药提醒时间 =====")
    remind_t = input("请设置每日提醒时间(格式 时:分:秒 例 21:00:00)：")
    # 先临时录入一条测试药品（实际由OCR上报入库）
    temp_med_id = 1
    set_remind_time(user_id, temp_med_id, remind_t)

    # 2. 启动MQTT服务
    client = mqtt_client.Client(
        client_id="drug_system_server",
        callback_api_version=mqtt_client.CallbackAPIVersion.VERSION2
    )
    client.username_pw_set(MQTT_USER, MQTT_PWD)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER, PORT)

    print("\n===== 系统启动完成 =====")
    print("1. 等待药品识别消息上报")
    print("2. 到达设定时间自动语音提醒服药")
    client.loop_forever()

if __name__ == "__main__":
    main()