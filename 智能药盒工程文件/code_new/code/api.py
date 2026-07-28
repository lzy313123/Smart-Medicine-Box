import os
from flask import Flask, request, jsonify
import db
from ocr import ocr_medicine_box
from qianfan_extract import extract_medicine_info, get_similar_medicine

app = Flask(__name__)
UPLOAD_FOLDER = "/home/ubuntu/语音播报/upload_img"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def save_upload_file(file):
    filename = file.filename
    save_path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(save_path)
    return save_path

# 硬件单图上传接口
@app.route("/api/upload_single", methods=["POST"])
def upload_single():
    if "img" not in request.files:
        return jsonify({"code": -1, "msg": "未携带图片文件"}), 400
    img_file = request.files["img"]
    img_path = save_upload_file(img_file)

    # 1. 百度OCR识别文本
    ocr_text = ocr_medicine_box(image_path=img_path)
    if not ocr_text:
        return jsonify({"code": -2, "msg": "OCR识别失败"})

    # 2. 千帆大模型提取结构化药品信息
    med_info = extract_medicine_info(ocr_text)
    if not med_info:
        return jsonify({"code": -3, "msg": "大模型解析药品信息失败", "ocr_text": ocr_text})

    # 3. 获取相似药品，并补充数据表需要的字段
    similar = get_similar_medicine(med_info["name"])
    med_info["similar_medicine"] = similar
    med_info["official_manual"] = ""  # 暂无完整说明书，填空

    # 4. 调用db.py封装函数存入数据库
    med_id = db.add_medicine(med_info)
    if med_id:
        db_msg = f"药品信息入库成功，数据库ID：{med_id}"
    else:
        db_msg = "入库失败，请检查MySQL服务/账号/数据表"

    return jsonify({
        "code": 0,
        "msg": "处理完成",
        "ocr_text": ocr_text,
        "medicine_info": med_info,
        "similar_medicine": similar,
        "db_status": db_msg
    })

# 小程序批量图片上传接口
@app.route("/api/upload_batch", methods=["POST"])
def upload_batch():
    if "imgs" not in request.files:
        return jsonify({"code": -1, "msg": "未携带图片文件"}), 400
    file_list = request.files.getlist("imgs")
    details = []
    for f in file_list:
        img_path = save_upload_file(f)
        ocr_text = ocr_medicine_box(image_path=img_path)
        med_info = extract_medicine_info(ocr_text) if ocr_text else None

        if med_info:
            similar = get_similar_medicine(med_info["name"])
            med_info["similar_medicine"] = similar
            med_info["official_manual"] = ""
            med_id = db.add_medicine(med_info)
            db_msg = f"入库成功 ID:{med_id}" if med_id else "入库失败"
        else:
            similar = "无"
            db_msg = "OCR识别或大模型解析失败"

        details.append({
            "filename": f.filename,
            "ocr_text": ocr_text,
            "medicine_info": med_info,
            "similar_medicine": similar,
            "db_info": db_msg
        })
    return jsonify({"code": 0, "msg": "批量处理完成", "details": details})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)