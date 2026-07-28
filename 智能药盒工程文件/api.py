import requests
import json
import re
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ------------------- 千帆平台API Key -------------------
API_KEY = "bce-v3/ALTAK-Vw4QgjKC3yxqSnGG6yCfK/ceb7824bbf782cab56796d5c597288410da324fc"
API_URL = "https://qianfan.baidubce.com/v2/chat/completions"

# ========== 全局请求配置：会话 + 自动重试 + 超时 ==========
session = requests.Session()
retry_strategy = Retry(
    total=3,
    backoff_factor=1,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["POST"]
)
adapter = HTTPAdapter(max_retries=retry_strategy)
session.mount("https://", adapter)
session.mount("http://", adapter)

# ------------------- 1. 提取药品信息（整合说明书内容，补齐所有字段） -------------------
def extract_medicine_info(ocr_text):
    if not ocr_text or len(ocr_text.strip()) == 0:
        print("❌ OCR文本为空，无法提取")
        return None

    prompt = f"""
你是专业药品信息整理人员，结合OCR识别文本 + 该药品官方完整说明书，**补全、修正以下所有字段**。
要求：
1. 严格按照JSON格式返回，只输出JSON，无多余文字、注释、解释；
2. 原文信息不足时，依据官方说明书权威内容填充完整，禁止出现"未知""未明确"；
3. 用法用量、禁忌、适应症、不良反应等字段，参考说明书内容优化描述，保证准确规范；
4. shelf_life 字段固定留空，由用户后续手动填写。

字段清单：
- name：药品通用名
- specification：药品完整规格
- dosage：标准用法用量
- shelf_life：有效期（填空字符串）
- contraindications：禁忌人群/场景
- indication：功能主治/适应症
- adverse_reactions：不良反应
- ingredients：主要成分
- manufacturer：生产厂家

待识别文本：
{ocr_text}

输出JSON示例：
{{
    "name": "复方多黏菌素B软膏",
    "specification": "10g/支",
    "dosage": "外用，每天两次，每次0.2g",
    "shelf_life": "",
    "contraindications": "对本品任一成分过敏者禁用",
    "indication": "用于预防皮肤割伤、擦伤、烧烫伤、手术伤口等皮肤创面的细菌感染和临时解除疼痛和不适",
    "adverse_reactions": "偶见过敏反应、瘙痒、烧灼感、红肿等",
    "ingredients": "硫酸多黏菌素B、硫酸新霉素、杆菌肽、盐酸利多卡因",
    "manufacturer": "浙江孚诺医药股份有限公司"
}}
"""

    payload = {
        "model": "ernie-3.5-8k",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": 1500
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {API_KEY}"
    }

    try:
        # 连接超时5s，读取超时90s
        response = session.post(API_URL, json=payload, headers=headers, timeout=(5, 90))
        response.raise_for_status()
        result = response.json()

        if "choices" in result and len(result["choices"]) > 0:
            json_text = result["choices"][0]["message"]["content"]
            json_match = re.search(r"\{[\s\S]*\}", json_text, re.DOTALL)
            if json_match:
                medicine_info = json.loads(json_match.group())
                print("✅ 药品信息（结合说明书已补全）：")
                print(json.dumps(medicine_info, indent=4, ensure_ascii=False))
                return medicine_info
        print("❌ 未提取到有效的JSON内容")
        return None
    except Exception as e:
        print(f"❌ 提取药品信息失败：{e}")
        return None

# ------------------- 2. 相似药品推荐（保留原有功能） -------------------
def get_similar_medicine(medicine_name):
    if not medicine_name or medicine_name == "未识别到药品名称":
        return "无相似药品推荐"

    prompt = f"""
分析「{medicine_name}」的成分与功效，推荐2款同类型药品，仅返回药名，中文逗号分隔，不要额外内容。
"""

    payload = {
        "model": "ernie-3.5-8k",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {API_KEY}"
    }

    try:
        response = session.post(API_URL, json=payload, headers=headers, timeout=(5, 90))
        result = response.json()
        similar = result["choices"][0]["message"]["content"].strip()
        print(f"✅ 同功效相似药品推荐：{similar}")
        return similar
    except Exception as e:
        print(f"❌ 获取相似药品失败：{e}")
        return "无相似药品推荐"

# ------------------- 移除 get_official_manual 函数（不再单独调用） -------------------