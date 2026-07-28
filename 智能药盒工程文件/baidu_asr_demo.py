import websocket
import json
import pyaudio
import threading
import uuid
import requests
import sys
import time

# ------------------- 你的鉴权信息 -------------------
APP_ID = 123675593
API_KEY = 'DB2JumLrgp88yYXkt9b1hqTK'
SECRET_KEY = 'ttJHT5UdPcog2IMt63wEa3aPlAYKA10h'

# 百度官方文档里的主地址，必须带sn参数
SN = str(uuid.uuid4())
WS_URL = f"wss://vop.baidu.com/realtime_asr?sn={SN}"

# 获取 Token（只拿一次）
def get_access_token():
    url = "https://openapi.baidu.com/oauth/2.0/token"
    params = {
        "grant_type": "client_credentials",
        "client_id": API_KEY,
        "client_secret": SECRET_KEY
    }
    response = requests.get(url, params=params)
    data = response.json()
    if "access_token" in data:
        print(f"✅ Token获取成功：{data['access_token'][:20]}...")
        return data["access_token"]
    else:
        print(f"❌ Token获取失败：{data}")
        sys.exit(1)

ACCESS_TOKEN = get_access_token()

# 录音参数（和百度要求完全一致）
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
CHUNK = int(RATE * 2 * 0.16)  # 160ms/帧，官方推荐大小

p = pyaudio.PyAudio()
stream = p.open(
    format=FORMAT,
    channels=CHANNELS,
    rate=RATE,
    input=True,
    frames_per_buffer=CHUNK
)

ws = None
is_recording = False
full_result = ""

# WebSocket 回调：拼接结果
def on_message(ws_, message):
    global full_result
    result = json.loads(message)
    if result.get("err_no") == 0:
        if result.get("type") == "MID_TEXT":
            print(f"\r识别中：{full_result}{result['result']}", end="")
        elif result.get("type") == "FIN_TEXT":
            full_result += result['result']
            print(f"\r识别完成：{full_result}")

def on_error(ws_, error):
    print(f"\n❌ 连接错误：{error}")

def on_close(ws_, close_status_code, close_msg):
    print(f"\n🔌 连接关闭：code={close_status_code}")

def on_open(ws_):
    print("\n🔌 WebSocket 连接已建立")
    # 严格遵循官方格式的初始化请求
    init_data = {
        "type": "START",
        "data": {
            "appid": APP_ID,
            "appkey": API_KEY,
            "token": ACCESS_TOKEN,
            "dev_pid": 1537,
            "cuid": "hardware_test",
            "format": "pcm",
            "sample": 16000
        }
    }
    ws_.send(json.dumps(init_data))
    time.sleep(0.5)
    print("✅ 初始化完成，可以开始录音了！")

# 音频发送线程：带连接状态检查
def audio_sender():
    global is_recording, ws
    while True:
        if is_recording and ws and ws.sock and ws.sock.connected:
            try:
                data = stream.read(CHUNK, exception_on_overflow=False)
                ws.send(data, websocket.ABNF.OPCODE_BINARY)
            except Exception as e:
                print(f"\n❌ 音频发送异常：{e}")
                is_recording = False
                break
        else:
            threading.Event().wait(0.01)

if __name__ == "__main__":
    print("=== 流式拼接实时语音识别（最终稳定版） ===")
    print("1. 按 回车 → 开始录音，边录边拼接结果")
    print("2. 再按 回车 → 结束录音，打印完整结果")
    print("3. 输入 exit → 退出程序\n")

    # 启动 WebSocket，带心跳包保持连接
    ws = websocket.WebSocketApp(
        WS_URL,
        on_open=on_open,
        on_message=on_message,
        on_error=on_error,
        on_close=on_close
    )
    threading.Thread(
        target=ws.run_forever,
        kwargs={"ping_interval": 10, "ping_timeout": 5},
        daemon=True
    ).start()

    # 启动音频发送线程
    threading.Thread(target=audio_sender, daemon=True).start()

    # 主循环：按回车控制录音
    while True:
        cmd = input("\n按回车开始录音（输入exit退出）：").strip()
        if cmd.lower() == "exit":
            print("正在退出...")
            if ws and ws.sock and ws.sock.connected:
                ws.send(json.dumps({"type": "FINISH"}))
                ws.close()
            stream.stop_stream()
            stream.close()
            p.terminate()
            break

        full_result = ""
        print("🎙️ 录音中（按回车结束）...")
        is_recording = True

        input()
        is_recording = False
        print("\n✅ 识别结束，完整结果：")
        print(full_result)

        if ws and ws.sock and ws.sock.connected:
            ws.send(json.dumps({"type": "FINISH"}))