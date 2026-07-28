import pyttsx3


def speak(text):
    """每次播报重新初始化引擎，解决只播一句的问题"""
    if not text or text.strip() == "":
        return

    engine = pyttsx3.init()
    engine.setProperty('rate', 170)  # 语速
    engine.setProperty('volume', 9.0)  # 音量

    print(f"🔊 正在播报：{text}")
    engine.say(text)
    engine.runAndWait()  # 强制等这句话播完再走