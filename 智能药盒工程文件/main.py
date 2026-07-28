from ocr import ocr_medicine_box, select_image, capture_image
from api import extract_medicine_info, get_similar_medicine
from tts import speak
from db import add_user, get_user_id, add_medicine, add_medication_record, add_health_data

def main():
    print("=" * 60)
    print("      智能药盒识别系统")
    print("=" * 60)

    # 1. 用户登录/注册
    username = input("请输入用户名：").strip()
    user_id = get_user_id(username)
    if not user_id:
        print("检测到新用户，正在注册...")
        user_id = add_user(username)
    if not user_id:
        print("用户初始化失败，程序退出")
        return

    # 2. 选择图片/拍照
    print("\n1. 选择本地图片")
    print("2. 摄像头拍照识别")
    choice = input("请输入选项（1/2）：")
    ocr_text = ""
    if choice == "1":
        path = select_image()
        if path:
            ocr_text = ocr_medicine_box(image_path=path)
    elif choice == "2":
        img_bytes = capture_image()
        if img_bytes:
            ocr_text = ocr_medicine_box(image_bytes=img_bytes)
    else:
        print("无效选项，退出")
        return

    if not ocr_text:
        print("未识别到图片内容")
        return

    # 3. 解析药品信息（已自动整合说明书内容）
    medicine_info = extract_medicine_info(ocr_text)
    if not medicine_info:
        print("药品信息解析失败")
        return

    # 4. 获取相似药品
    medicine_info["similar_medicine"] = get_similar_medicine(medicine_info["name"])
    # 移除原有的 official_manual 赋值，不再使用该字段
    medicine_info["official_manual"] = ""

    # 5. 手动补充有效期
    speak("请输入药品有效期")
    shelf = input("请输入有效期：").strip()
    medicine_info["shelf_life"] = shelf

    # 6. 语音播报
    speak(f"药品名称：{medicine_info['name']}")
    speak(f"规格：{medicine_info['specification']}")
    speak(f"用法用量：{medicine_info['dosage']}")
    speak(f"禁忌：{medicine_info['contraindications']}")

    # 7. 写入药品、服药记录
    med_id = add_medicine(medicine_info)
    if med_id:
        add_medication_record(user_id, med_id, medicine_info["dosage"])

    # 8. 可选录入健康数据
    flag = input("\n是否录入本次健康数据？(y/n)：").strip().lower()
    if flag == "y":
        bp = input("输入血压(如120/80)：").strip()
        hr = input("输入心率：").strip()
        bs = input("输入血糖：").strip()
        add_health_data(user_id, bp, hr, bs)

    print("\n===== 全流程执行完毕 =====")

if __name__ == "__main__":
    main()