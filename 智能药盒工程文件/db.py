import pymysql
from pymysql import Error

# ==================== 数据库连接配置 ====================
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "136068Lzy$$",  # 改成你自己的密码
    "database": "medicine_db",
    "charset": "utf8mb4",
    "autocommit": False  # 手动事务提交，保证数据安全
}
#数据库链接地址也需要改成服务器IP
# ==================== 通用工具：获取数据库连接 ====================
def get_db_conn():
    """获取数据库连接"""
    try:
        conn = pymysql.connect(**DB_CONFIG)
        return conn
    except Error as e:
        print(f"数据库连接失败：{e}")
        return None

# ==================== 1. 用户表操作 ====================
def add_user(username, phone=None, age=None, gender=None):
    """
    新增用户，用户名唯一
    :return: 成功返回 user_id，用户已存在/失败返回 None
    """
    conn = get_db_conn()
    if not conn:
        return None
    cursor = conn.cursor()

    # 先判断用户是否存在
    check_sql = "SELECT id FROM users WHERE username = %s"
    cursor.execute(check_sql, (username,))
    if cursor.fetchone():
        print(f"[提示] 用户 {username} 已存在")
        cursor.close()
        conn.close()
        return None

    # 新增用户
    insert_sql = """
    INSERT INTO users (username, phone, age, gender)
    VALUES (%s, %s, %s, %s)
    """
    try:
        cursor.execute(insert_sql, (username, phone, age, gender))
        conn.commit()
        user_id = cursor.lastrowid  # 获取新增用户ID
        print(f"[成功] 新增用户 {username}，ID：{user_id}")
        return user_id
    except Error as e:
        conn.rollback()
        print(f"[错误] 新增用户失败：{e}")
        return None
    finally:
        cursor.close()
        conn.close()

def get_user_id(username):
    """根据用户名查询用户ID"""
    conn = get_db_conn()
    if not conn:
        return None
    cursor = conn.cursor()
    sql = "SELECT id FROM users WHERE username = %s"
    cursor.execute(sql, (username,))
    res = cursor.fetchone()
    cursor.close()
    conn.close()
    return res[0] if res else None

# ==================== 2. 药品表操作 ====================
def add_medicine(med_info):
    """
    新增药品信息
    :param med_info: 药品字典
    :return: 成功返回 medicine_id，失败返回 None
    """
    conn = get_db_conn()
    if not conn:
        return None
    cursor = conn.cursor()

    insert_sql = """
    INSERT INTO medicines 
    (name, specification, dosage, shelf_life, contraindications,
     indication, adverse_reactions, ingredients, manufacturer,
     official_manual, similar_medicine)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    params = (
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
    )

    try:
        cursor.execute(insert_sql, params)
        conn.commit()
        med_id = cursor.lastrowid
        print(f"[成功] 新增药品 {med_info['name']}，ID：{med_id}")
        return med_id
    except Error as e:
        conn.rollback()
        print(f"[错误] 新增药品失败：{e}")
        return None
    finally:
        cursor.close()
        conn.close()

# ==================== 3. 服药记录表操作（关联用户+药品） ====================
def add_medication_record(user_id, medicine_id, take_dosage=""):
    """新增服药记录"""
    conn = get_db_conn()
    if not conn:
        return False
    cursor = conn.cursor()
    sql = """
    INSERT INTO medication_records (user_id, medicine_id, dosage)
    VALUES (%s, %s, %s)
    """
    try:
        cursor.execute(sql, (user_id, medicine_id, take_dosage))
        conn.commit()
        print("[成功] 服药记录已保存")
        return True
    except Error as e:
        conn.rollback()
        print(f"[错误] 新增服药记录失败：{e}")
        return False
    finally:
        cursor.close()
        conn.close()

# ==================== 4. 健康数据表操作 ====================
def add_health_data(user_id, bp=None, hr=None, bs=None):
    """新增用户健康数据"""
    conn = get_db_conn()
    if not conn:
        return False
    cursor = conn.cursor()
    sql = """
    INSERT INTO health_data (user_id, blood_pressure, heart_rate, blood_sugar)
    VALUES (%s, %s, %s, %s)
    """
    try:
        cursor.execute(sql, (user_id, bp, hr, bs))
        conn.commit()
        print("[成功] 健康数据已保存")
        return True
    except Error as e:
        conn.rollback()
        print(f"[错误] 新增健康数据失败：{e}")
        return False
    finally:
        cursor.close()
        conn.close()