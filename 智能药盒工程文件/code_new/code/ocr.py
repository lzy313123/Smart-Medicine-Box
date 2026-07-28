import requests
import base64
import os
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
    resp = requests.post(url, data=data)
    return resp.json()["access_token"]

def ocr_medicine_box(image_path=None, image_bytes=None):
    """
    百度通用高精度OCR
    :param image_path: 本地图片文件路径
    :param image_bytes: 图片二进制字节流（接口上传文件使用）
    :return: 识别纯文本字符串，失败返回空字符串
    """
    if not image_path and not image_bytes:
        return ""

    if image_path:
        try:
            with open(image_path, "rb") as f:
                image_bytes = f.read()
        except Exception as e:
            print("读取本地图片失败：", e)
            return ""

    image_base64 = base64.b64encode(image_bytes).decode()
    token = get_access_token()
    url = f"https://aip.baidubce.com/rest/2.0/ocr/v1/accurate_basic?access_token={token}"
    data = {
        'image': image_base64,
        'language_type': 'CHN_ENG',
        'detect_direction': 'true'
    }
    res = requests.post(url, data=data)
    result = res.json()

    if "words_result" in result:
        text = "\n".join([w["words"] for w in result["words_result"]])
        print("✅ OCR识别成功：\n", text)
        return text
    else:
        print("❌ OCR调用失败", result)
        return ""

# ========== 以下GUI/摄像头函数服务器无法使用，直接删除 ==========
# def select_image(): ...
# def capture_image(): ...