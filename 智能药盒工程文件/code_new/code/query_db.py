import pymysql
from pprint import pprint

# 数据库配置（和你 db.py 里的一样）
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "Root@123456",  # 你的数据库密码
    "database": "medicine_db",
    "charset": "utf8mb4"
}

def query_all_medicines():
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)  # 以字典形式返回结果，方便查看

        sql = "SELECT * FROM medicines ORDER BY create_time DESC;"
        cursor.execute(sql)
        results = cursor.fetchall()

        print(f"✅ 共查询到 {len(results)} 条药品记录：\n")
        for idx, med in enumerate(results, 1):
            print(f"===== 第 {idx} 条记录 =====")
            pprint(med)  # 格式化打印，结构清晰
            print("-" * 40)

        cursor.close()
        db.close()

    except Exception as e:
        print(f"❌ 查询失败：{e}")

if __name__ == "__main__":
    query_all_medicines()