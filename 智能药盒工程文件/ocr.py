import requests
import base64
import os
import tkinter as tk
from tkinter import filedialog
import cv2

API_KEY = '1ToY915gtIn0eWWVtSCrLr3Z'
SECRET_KEY = 'lE3ZK8CknqYRGDZsiyQzUQcDnmKTHk1n'

def get_access_token():
    url = "https://aip.baidubce.com/oauth/2.0/token"
    data = {
        'grant_type': 'client_credentials',
        'client_id': API_KEY,
        'client_secret': SECRET_KEY
    }
    return requests.post(url, data=data).json()["access_token"]

def ocr_medicine_box(image_path=None, image_bytes=None):
    if not image_path and not image_bytes:
        return ""

    if image_path:
        with open(image_path, "rb") as f:
            image_bytes = f.read()

    image_base64 = base64.b64encode(image_bytes).decode()

    url = f"https://aip.baidubce.com/rest/2.0/ocr/v1/accurate_basic?access_token={get_access_token()}"
    data = {
        'image': image_base64,
        'language_type': 'CHN_ENG',
        'detect_direction': 'true'
    }
    res = requests.post(url, data=data)
    result = res.json()

    if "words_result" in result:
        text = "\n".join([w["words"] for w in result["words_result"]])
        print("✅ OCR识别成功：")
        print(text)
        return text
    else:
        print("❌ OCR失败", result)
        return ""

def select_image():
    root = tk.Tk()
    root.withdraw()
    return filedialog.askopenfilename(
        filetypes=[("图片", "*.jpg;*.png;*.jpeg")]
    )

def capture_image():
    cap = cv2.VideoCapture(0)
    print("📷 按空格拍照，ESC退出")

    while True:
        ret, frame = cap.read()
        cv2.imshow("拍照", frame)
        k = cv2.waitKey(1) & 0xFF

        if k == 27:
            cap.release()
            cv2.destroyAllWindows()
            return None
        if k == ord(' '):
            _, buf = cv2.imencode(".jpg", frame)
            cap.release()
            cv2.destroyAllWindows()
            return buf.tobytes()