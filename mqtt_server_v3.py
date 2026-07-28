#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MQTT 服务端 v3 - 智能药盒全链路
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ESP32拍照 → JPEG → OCR → 千帆AI → DB → TTS+屏幕下发
  手表BLE取药事件 → medication_records记录
  定时提醒 → 查schedule → 查是否已服药 → 跳过或提醒
  日志持久化到文件
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
import json, os, time, uuid, threading, logging
from datetime import datetime, date
import pymysql
from paho.mqtt import client as mqtt_client

# ===================== 配置 =====================
DB_CFG = {"host": "127.0.0.1", "user": "root", "password": "Root@123456",
          "database": "medicine_db", "charset": "utf8mb4"}
BROKER, PORT = "127.0.0.1", 1883
MQTT_USER, MQTT_PWD = "esp_server", "MQTT@123456"
DEVICE_ID = "med-device-001"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "mqtt_server_v3.log")
IMG_SAVE_DIR = os.path.expanduser("~/mqtt_upload_img")
os.makedirs(IMG_SAVE_DIR, exist_ok=True)

# MQTT 主题
TOPIC_UP_OCR       = f"med/{DEVICE_ID}/ocr/up/text"
TOPIC_UP_HEALTH    = f"med/{DEVICE_ID}/data/up/health"
TOPIC_UP_EVENT     = f"med/{DEVICE_ID}/event/up/+"   # 取药/开关盖等事件
TOPIC_DOWN_TTS     = f"med/{DEVICE_ID}/voice/down/tts"
TOPIC_DOWN_DISPLAY = f"med/{DEVICE_ID}/display/down/info"

JPEG_HEADER = b'\xff\xd8\xff'
last_notice_minute = ""

# ===================== 日志 =====================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

# ===================== 数据库 =====================
def get_db_conn():
    return pymysql.connect(**DB_CFG)

def add_medicine(med_info):
    """药品信息入库"""
    conn = get_db_conn(); cur = conn.cursor()
    sql = """INSERT INTO medicines(name,specification,dosage,shelf_life,contraindications,
indication,adverse_reactions,ingredients,manufacturer,official_manual,similar_medicine)
VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"""
    cur.execute(sql, (
        med_info.get("name",""), med_info.get("specification",""),
        med_info.get("dosage",""), med_info.get("shelf_life",""),
        med_info.get("contraindications",""), med_info.get("indication",""),
        med_info.get("adverse_reactions",""), med_info.get("ingredients",""),
        med_info.get("manufacturer",""), med_info.get("official_manual",""),
        med_info.get("similar_medicine","")
    ))
    conn.commit(); mid = cur.lastrowid
    cur.close(); conn.close()
    log.info(f"💾 药品入库 ID={mid} | {med_info.get('name','')}")
    return mid

def get_medicine_id_by_name(name):
    """根据药品名查询最新ID"""
    conn = get_db_conn(); cur = conn.cursor()
    cur.execute("SELECT id FROM medicines WHERE name=%s ORDER BY id DESC LIMIT 1", (name,))
    row = cur.fetchone()
    cur.close(); conn.close()
    return row[0] if row else None

def add_medication_record(user_id=1, medicine_id=None, medicine_name="", dosage=""):
    """写服药记录"""
    if not medicine_id and medicine_name:
        medicine_id = get_medicine_id_by_name(medicine_name)
    if not medicine_id:
        medicine_id = 1  # fallback
    conn = get_db_conn(); cur = conn.cursor()
    try:
        cur.execute("""INSERT INTO medication_records (user_id, medicine_id, dosage, take_time)
                       VALUES (%s, %s, %s, NOW())""", (user_id, medicine_id, dosage))
        conn.commit()
        log.info(f"💊 服药记录已保存 user={user_id} med_id={medicine_id}")
        return True
    except Exception as e:
        conn.rollback()
        log.error(f"❌ 服药记录失败: {e}")
        return False
    finally:
        cur.close(); conn.close()

def check_taken_this_hour(user_id, medicine_id):
    """检查当前小时是否有服药记录（防止重复提醒）"""
    conn = get_db_conn(); cur = conn.cursor()
    cur.execute("""SELECT COUNT(*) FROM medication_records
                   WHERE user_id=%s AND medicine_id=%s
                   AND DATE(take_time)=CURDATE()
                   AND HOUR(take_time)=HOUR(NOW())""", (user_id, medicine_id))
    count = cur.fetchone()[0]
    cur.close(); conn.close()
    return count > 0

# ===================== 消息下发 =====================
def send_tts_msg(client, voice_text):
    """下发TTS语音播报"""
    payload = {"deviceId": DEVICE_ID, "msgType": "tts_play",
               "timestamp": int(time.time()*1000), "data": {"voiceText": voice_text}}
    msg = json.dumps(payload, ensure_ascii=False)
    res = client.publish(TOPIC_DOWN_TTS, msg, qos=1)
    if res[0] == 0:
        log.info(f"🔊 TTS已下发: {voice_text}")
    else:
        log.error(f"❌ TTS下发失败 rc={res[0]}")

def send_display_msg(client, med_info):
    """下发结构化药品信息到ESP32屏幕"""
    payload = {
        "deviceId": DEVICE_ID,
        "msgType": "display_medicine_info",
        "timestamp": int(time.time()*1000),
        "data": {
            "name": med_info.get("name", "未知药品"),
            "specification": med_info.get("specification", ""),
            "dosage": med_info.get("dosage", ""),
            "contraindications": med_info.get("contraindications", ""),
            "indication": med_info.get("indication", ""),
            "adverse_reactions": med_info.get("adverse_reactions", ""),
            "ingredients": med_info.get("ingredients", ""),
            "manufacturer": med_info.get("manufacturer", ""),
            "similarMedicine": med_info.get("similar_medicine", "")
        }
    }
    msg = json.dumps(payload, ensure_ascii=False)
    res = client.publish(TOPIC_DOWN_DISPLAY, msg, qos=1)
    if res[0] == 0:
        log.info(f"🖥️ 显示数据已下发: {payload['data']['name']}")
    else:
        log.error(f"❌ 显示下发失败 rc={res[0]}")

# ===================== 图片流水线 =====================
def process_image_pipeline(img_path, client):
    """JPEG图片→OCR→千帆→DB→TTS+屏幕显示"""
    log.info(f"\n{'='*50}\n📷 [流水线] 处理: {os.path.basename(img_path)}\n{'='*50}")

    from ocr import ocr_medicine_box
    ocr_text = ocr_medicine_box(image_path=img_path)

    if not ocr_text:
        log.warning("⚠️ [流水线] OCR 返回空文本")
        send_tts_msg(client, "图片识别失败，请重新拍摄")
        return None

    log.info(f"✅ [流水线] OCR 成功 ({len(ocr_text)} 字符)")

    from qianfan_extract import extract_medicine_info, get_similar_medicine
    med_info = extract_medicine_info(ocr_text)

    if not med_info:
        log.warning("⚠️ [流水线] 千帆AI提取失败")
        send_tts_msg(client, "药品信息解析失败")
        return None

    log.info(f"💊 [流水线] 识别到: {med_info.get('name','未知')}")

    # 相似药品 + 入库
    med_info["similar_medicine"] = get_similar_medicine(med_info["name"])
    med_info["official_manual"] = ""
    med_id = add_medicine(med_info)

    # 下发TTS语音
    name = med_info.get("name","未知药品")
    dosage = med_info.get("dosage","")
    tts = f"已识别药品{name}，用法用量：{dosage}，请按时取药服用。" if dosage else f"已识别药品{name}，请按时取药服用。"
    send_tts_msg(client, tts)

    # 下发屏幕显示数据
    send_display_msg(client, med_info)

    log.info(f"🎉 [流水线] 全链路完成: {name} (ID={med_id})")
    return {"med_info": med_info, "med_id": med_id, "ocr_text": ocr_text}

# ===================== 消息处理器 =====================
def handle_ocr_text(client, d):
    """处理ESP32上传的OCR文本（非JPEG模式）"""
    ocr_text = d.get("data", {}).get("ocrRawText", "")
    if not ocr_text:
        log.warning("[OCR文本] data.ocrRawText 为空")
        return

    log.info(f"[OCR文本] 收到 {len(ocr_text)} 字符")
    from qianfan_extract import extract_medicine_info, get_similar_medicine

    med_info = extract_medicine_info(ocr_text)
    if not med_info:
        log.warning("[OCR文本] 千帆AI提取失败")
        send_tts_msg(client, "药品信息识别失败")
        return

    med_info["similar_medicine"] = get_similar_medicine(med_info["name"])
    med_info["official_manual"] = ""
    med_id = add_medicine(med_info)

    # 下发到TTS + 屏幕
    send_tts_msg(client, f"识别到药品：{med_info.get('name','未知')}")
    send_display_msg(client, med_info)
    log.info(f"[OCR文本] 完成: {med_info.get('name')} (ID={med_id})")

def handle_health_data(client, d):
    """处理健康数据上报"""
    data = d.get("data", {})
    uid = data.get("userId")
    if not uid:
        log.warning("[健康] 缺少userId")
        return

    bp = data.get("bloodPressure", "")
    hr = data.get("heartRate", "")
    bs = data.get("bloodSugar", "")

    from db import add_health_data
    add_health_data(uid, bp, hr, bs)
    log.info(f"[健康] user={uid} BP={bp} HR={hr} BS={bs}")

def handle_pill_taken(client, d):
    """处理取药事件（手表BLE→ESP32→MQTT）"""
    data = d.get("data", {})
    user_id = data.get("userId", 1)
    medicine_name = data.get("medicineName", "")
    dosage = data.get("dosage", "")
    slot = data.get("slotIndex", 0)

    # 写服药记录
    add_medication_record(user_id=user_id, medicine_name=medicine_name, dosage=dosage)

    # 下发确认
    if medicine_name:
        send_tts_msg(client, f"已记录服用{medicine_name}，真棒！")
        # 更新屏幕
        send_display_msg(client, {"name": medicine_name, "dosage": dosage})
    else:
        send_tts_msg(client, "已记录取药，请按时服药")

    log.info(f"[取药] user={user_id} med={medicine_name} slot={slot}")

# ===================== 定时提醒 =====================
def remind_loop(client):
    """每30秒检查服药计划，避免重复提醒"""
    global last_notice_minute
    while True:
        now = datetime.now()
        curr = now.strftime("%H:%M")
        try:
            conn = get_db_conn()
            cur = conn.cursor()
            cur.execute("""SELECT s.user_id, m.id, m.name, s.remind_time
                           FROM user_med_schedule s
                           LEFT JOIN medicines m ON s.medicine_id = m.id
                           WHERE LEFT(s.remind_time,5)=%s""", (curr,))
            rows = cur.fetchall()
            cur.close()
            conn.close()

            if rows and curr != last_notice_minute:
                for user_id, med_id, med_name, remind_time in rows:
                    # 查当前小时是否已服药
                    if med_id and check_taken_this_hour(user_id, med_id):
                        log.info(f"[提醒] {med_name} user={user_id} 已服药，跳过提醒")
                        continue
                    name = med_name or "药品"
                    send_tts_msg(client, f"现在是服药时间，请服用 {name}")
                last_notice_minute = curr
        except Exception as e:
            log.error(f"[提醒] 异常: {e}")
        time.sleep(30)

# ===================== MQTT事件 =====================
def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        log.info("✅ MQTT 连接 EMQX 成功")
        client.subscribe(TOPIC_UP_OCR, qos=1)
        client.subscribe(TOPIC_UP_HEALTH, qos=1)
        client.subscribe(TOPIC_UP_EVENT, qos=1)
        threading.Thread(target=remind_loop, args=(client,), daemon=True).start()
        log.info("📋 已订阅: OCR/健康/事件 主题")
    else:
        log.error(f"❌ MQTT 连接失败 rc={rc}")

def on_message(client, userdata, msg):
    """统一消息入口 - 自动识别JPEG/JSON"""
    payload = msg.payload
    topic = msg.topic

    try:
        # ── JPEG 图片数据 ──
        if len(payload) > 4 and payload[:3] == JPEG_HEADER:
            log.info(f"📸 [JPEG] 主题:{topic} 大小:{len(payload)}字节")
            img_path = save_jpeg_to_file(payload)
            process_image_pipeline(img_path, client)
            return

        # ── JSON 数据 ──
        try:
            d = json.loads(payload.decode("utf-8"))
        except Exception:
            log.warning(f"⚠️ 未知格式 主题:{topic} 大小:{len(payload)}")
            return

        mt = d.get("msgType", "")
        log.info(f"📩 [JSON] 主题:{topic} type:{mt}")

        if mt == "ocr_text_upload":
            handle_ocr_text(client, d)
        elif mt == "health_record_upload":
            handle_health_data(client, d)
        elif mt in ("pill_taken", "pill_taken_event"):
            handle_pill_taken(client, d)
        else:
            log.info(f"⏭️ 未处理的消息类型: {mt}")

    except Exception as e:
        log.error(f"❌ 消息处理异常: {e}")
        import traceback
        traceback.print_exc()

def save_jpeg_to_file(payload):
    """保存JPEG到磁盘"""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    uid = str(uuid.uuid4())[:8]
    fpath = os.path.join(IMG_SAVE_DIR, f"esp32_capture_{ts}_{uid}.jpg")
    with open(fpath, "wb") as f:
        f.write(payload)
    log.info(f"💾 JPEG已保存: {fpath} ({len(payload)} 字节)")
    return fpath

# ===================== 启动 =====================
def main():
    log.info("="*50)
    log.info("  智能药盒 MQTT 服务端 v3.0")
    log.info(f"  EMQX: {BROKER}:{PORT}")
    log.info(f"  设备: {DEVICE_ID}")
    log.info(f"  日志: {LOG_FILE}")
    log.info(f"  图片: {IMG_SAVE_DIR}")
    log.info("="*50)

    client = mqtt_client.Client(
        client_id="med_backend_server_v3",
        callback_api_version=mqtt_client.CallbackAPIVersion.VERSION2
    )
    client.username_pw_set(MQTT_USER, MQTT_PWD)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(BROKER, PORT)

    log.info("🚀 启动完成，等待消息...")
    client.loop_forever()

if __name__ == "__main__":
    main()
