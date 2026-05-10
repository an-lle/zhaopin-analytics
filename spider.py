import os
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
import pymysql
import time
import random
import sys

# --- 智联招聘城市代码对照表 ---
CITY_CODES = {
    "1":  ("jl582", "全国"),
    "2":  ("bj765", "北京"),
    "3":  ("sh763", "上海"),
    "4":  ("gz763", "广州"),
    "5":  ("sz763", "深圳"),
    "6":  ("hz765", "杭州"),
    "7":  ("cd765", "成都"),
    "8":  ("wh765", "武汉"),
    "9":  ("nj765", "南京"),
    "10": ("tj765", "天津"),
    "11": ("cq765", "重庆"),
    "12": ("su765", "苏州"),
    "13": ("xa765", "西安"),
    "14": ("cs765", "长沙"),
    "15": ("qd765", "青岛"),
    "16": ("dl765", "大连"),
    "17": ("jn765", "济南"),
    "18": ("fz765", "福州"),
    "19": ("xm765", "厦门"),
    "20": ("hf765", "合肥"),
    "21": ("zz765", "郑州"),
    "22": ("sjz765", "石家庄"),
    "23": ("ty765", "太原"),
    "24": ("sy765", "沈阳"),
    "25": ("cc765", "长春"),
    "26": ("heb765", "哈尔滨"),
    "27": ("km765", "昆明"),
    "28": ("gy765", "贵阳"),
    "29": ("nn765", "南宁"),
    "30": ("hk765", "海口"),
}


def select_city():
    """交互式选择城市，返回城市代码"""
    print("\n" + "=" * 50)
    print("  智联招聘 - 请选择要爬取的城市")
    print("=" * 50)
    for key, (code, name) in CITY_CODES.items():
        print(f"  {key:>2}. {name} ({code})")
    print("=" * 50)

    while True:
        choice = input("请输入城市编号（直接回车默认=全国）: ").strip()
        if choice == "":
            code, name = CITY_CODES["1"]
            print(f"已选择: {name}\n")
            return code
        if choice in CITY_CODES:
            code, name = CITY_CODES[choice]
            print(f"已选择: {name}\n")
            return code
        print("输入无效，请输入列表中的编号。")


# --- 数据库配置 ---
DB_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': 'anhang123..',  # 你的数据库密码
    'database': 'zhaopin',  # 你的数据库名
    'charset': 'utf8mb4'
}


def init_browser():
    """初始化 Selenium 浏览器"""
    chrome_options = Options()
    # 如果你不想看浏览器弹出来一直闪，可以取消下面这行的注释，开启“无头模式”（后台静默运行）
    # chrome_options.add_argument('--headless')

    # 添加一些伪装参数，防止被识别为自动化测试工具
    chrome_options.add_argument('--disable-blink-features=AutomationControlled')
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option('useAutomationExtension', False)

    # 优先使用项目目录下的本地 chromedriver，否则使用 PATH 中的
    project_dir = os.path.dirname(os.path.abspath(__file__))
    chromedriver_path = os.path.join(project_dir, "chromedriver.exe")
    if os.path.exists(chromedriver_path):
        driver = webdriver.Chrome(
            service=Service(executable_path=chromedriver_path),
            options=chrome_options
        )
    else:
        driver = webdriver.Chrome(options=chrome_options)
    # 执行 CDP 命令，进一步隐藏 WebDriver 痕迹
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": """
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            })
        """
    })
    return driver


def get_job_info(driver, url, cursor, db_conn):
    try:
        driver.get(url)

        # --- 核心：显式等待 ---
        # 告诉浏览器：最多等 15 秒，直到页面里出现了 class 包含 'jobinfo__name' 的元素为止
        # 只要它出现了，就说明动态数据加载完毕了！
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ".jobinfo__name"))
        )

        # 稍微再随机休息一下，模仿人类看网页的停顿
        time.sleep(random.uniform(1.5, 3.0))

        # 拿到最终渲染完成的完整 HTML 源码
        page_source = driver.page_source

    except Exception as e:
        print(f"页面加载失败或超时: {url} | 报错: {e}")
        return

    # 把源码丢给 BeautifulSoup 解析
    soup = BeautifulSoup(page_source, "html.parser")

    # --- 黑科技定位：自动寻找包含 jobinfo 和 companyinfo 的外层容器 ---
    # 我们寻找同时包含内部 `div.jobinfo` 和 `div.companyinfo` 的直接父级 div
    job_list = soup.find_all(
        lambda tag: tag.name == 'div'
                    and tag.find("div", class_=lambda c: c and "jobinfo" in c and "jobinfo_" not in c)
                    and tag.find("div", class_=lambda c: c and "companyinfo" in c and "companyinfo_" not in c)
    )

    if not job_list:
        print("警告：未能在当前页面找到职位卡片结构，可能网页结构已变或被反爬拦截。")
        return

    for job in job_list:
        try:
            # 1. 职位名称
            title_tag = job.find("a", class_="jobinfo__name")
            title = title_tag.get_text(strip=True) if title_tag else "未知职位"

            # 2. 薪资
            salary_tag = job.find("p", class_="jobinfo__salary")
            salary = salary_tag.get_text(strip=True) if salary_tag else "面议"

            # 3. 经验与学历
            req_tags = job.find_all("div", class_="jobinfo__other-info-item")
            requirements = " | ".join([tag.get_text(strip=True) for tag in req_tags]) if req_tags else "无特殊要求"

            # 4. 公司名称
            company_tag = job.find("a", class_="companyinfo__name")
            company = company_tag.get_text(strip=True) if company_tag else "未知公司"

            # 5. 公司标签
            comp_tags = job.find_all("div", class_="joblist-box__item-tag")
            company_tags_str = " | ".join([tag.get_text(strip=True) for tag in comp_tags]) if comp_tags else "无标签"

            # --- 数据库插入逻辑 ---
            insert_sql = """
                         INSERT INTO recruitment_data (job_title, salary, requirements, company_name, company_tags)
                         VALUES (%s, %s, %s, %s, %s) \
                         """
            cursor.execute(insert_sql, (title, salary, requirements, company, company_tags_str))
            db_conn.commit()

            print(f"入库成功: {title} | 公司: {company} | 薪资: {salary}")

        except Exception as e:
            print(f"处理单条招聘信息时出错: {e}")
            db_conn.rollback()
            continue


def main():
    # 1. 建立数据库连接
    try:
        db_conn = pymysql.connect(**DB_CONFIG)
        cursor = db_conn.cursor()
        print("数据库连接成功！")
    except pymysql.MySQLError as e:
        print(f"数据库连接失败: {e}")
        return

    # 2. 初始化浏览器引擎
    print("正在启动浏览器...")
    driver = init_browser()

    if len(sys.argv) > 1:
        city_code = sys.argv[1]
    else:
        city_code = select_city()

    base_url = f"https://www.zhaopin.com/sou/{city_code}/p{{}}"

    print(f"\n🎯 [爬虫调度] 收到抓取指令，当前目标城市代码: {city_code}")

    try:
        for i in range(1, 5):  # 先测试抓取前 5 页
            url = base_url.format(i)
            print(f"\n--- 正在爬取第 {i} 页: {url} ---")

            get_job_info(driver, url, cursor, db_conn)

            # 翻页延时，保护账号和 IP
            time.sleep(random.uniform(3.0, 6.0))

    finally:
        # 3. 关闭浏览器和数据库连接
        driver.quit()
        cursor.close()
        db_conn.close()
        print("\n数据抓取完毕，浏览器已关闭，数据库连接已断开。")


if __name__ == "__main__":
    main()