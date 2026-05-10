import pandas as pd
import pymysql
import re
import numpy as np

# --- 数据库配置 ---
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': 'anhang123..',  # 你的密码
    'database': 'zhaopin',  # 你的数据库
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor
}
TABLE_NAME = 'recruitment_data'


def load_data_from_db(db_conn):
    """从数据库读取全部数据"""
    with db_conn.cursor() as cursor:
        cursor.execute(f"SELECT * FROM {TABLE_NAME}")
        data = cursor.fetchall()
        return pd.DataFrame(data)


def parse_salary(salary_str):
    """核心清洗逻辑：提取最低、最高、平均薪资"""
    if pd.isna(salary_str) or '面议' in str(salary_str) or '未知' in str(salary_str):
        return pd.Series([None, None, None])

    salary_str = str(salary_str).lower()
    matches = re.findall(r'(\d+(?:\.\d+)?)', salary_str)

    if len(matches) >= 2:
        min_s = float(matches[0])
        max_s = float(matches[1])
        if 'k' in salary_str or '千' in salary_str:
            min_s *= 1000
            max_s *= 1000
        elif '万' in salary_str:
            min_s *= 10000
            max_s *= 10000
        avg_s = (min_s + max_s) / 2
        return pd.Series([int(min_s), int(max_s), int(avg_s)])

    elif len(matches) == 1:
        single_s = float(matches[0])
        if 'k' in salary_str or '千' in salary_str:
            single_s *= 1000
        elif '万' in salary_str:
            single_s *= 10000
        return pd.Series([int(single_s), int(single_s), int(single_s)])

    return pd.Series([None, None, None])


def remove_duplicates(db_conn):
    """
    核心去重逻辑：查找公司名 (company_name) 和 职位名 (job_title) 完全相同的记录，
    只保留最早抓取的一条（ID 最小的），自动删除多余的重复项。
    """
    try:
        with db_conn.cursor() as cursor:
            # 高效去重 SQL 语句
            delete_sql = f"""
                DELETE t1 FROM {TABLE_NAME} t1
                INNER JOIN {TABLE_NAME} t2 
                WHERE t1.id > t2.id 
                AND t1.company_name = t2.company_name 
                AND t1.job_title = t2.job_title;
            """
            cursor.execute(delete_sql)
            deleted_count = cursor.rowcount  # 获取被删掉的重复行数
            db_conn.commit()

            if deleted_count > 0:
                print(f"🧹 去重完毕！发现并自动删除了 {deleted_count} 条重复的岗位数据。")
            else:
                print("✨ 检查完毕，数据库中没有发现重复数据。")

    except pymysql.MySQLError as e:
        print(f"去重操作失败: {e}")
        db_conn.rollback()


def main():
    try:
        # 1. 连接数据库
        db_conn = pymysql.connect(**DB_CONFIG)
        print("数据库连接成功，开始执行数据清洗流水线...")

        # --- 新增：2. 第一道工序，先进行自动去重 ---
        remove_duplicates(db_conn)

        # 3. 读取并转化为 DataFrame (去重后的干净数据)
        df = load_data_from_db(db_conn)

        if df.empty:
            print("表中没有数据，操作结束。")
            return

        print(f"当前数据库保留了 {len(df)} 条有效数据，开始清洗薪资...")

        # 4. 应用清洗函数，生成三列新数据
        df[['min_salary', 'max_salary', 'avg_salary']] = df['salary'].apply(parse_salary)

        # Pandas 里的 NaN 无法直接存入 MySQL，需要替换为 Python 的 None
        df = df.replace({np.nan: None})

        # 5. 准备回写数据库的数据
        update_df = df[['min_salary', 'max_salary', 'avg_salary', 'id']].dropna(subset=['id'])
        update_data_list = update_df.values.tolist()

        # 6. 批量更新到 MySQL
        print("薪资提取完毕，准备覆盖写入数据库...")
        with db_conn.cursor() as cursor:
            update_sql = f"""
                UPDATE {TABLE_NAME} 
                SET min_salary = %s, max_salary = %s, avg_salary = %s 
                WHERE id = %s
            """
            cursor.executemany(update_sql, update_data_list)
            db_conn.commit()

        print(f"完美收工！成功将 {len(update_data_list)} 条清洗后的薪资数据更新回数据库。")

    except pymysql.MySQLError as e:
        print(f"数据库操作失败: {e}")
        if 'db_conn' in locals():
            db_conn.rollback()
    finally:
        if 'db_conn' in locals():
            db_conn.close()


if __name__ == "__main__":
    main()
