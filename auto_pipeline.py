import subprocess
import time
from datetime import datetime
from apscheduler.schedulers.blocking import BlockingScheduler


def job_pipeline():
    """
    核心流水线：循环调度多个城市的爬虫任务，最后统一清洗
    """
    print(f"\n{'='*40}")
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 🚀 开始执行自动化增量数据流水线...")
    
    # 1. 定义你要轮询的城市任务队列 (你可以随时在这里添加更多城市代码)
    # 1. 定义你要轮询的城市任务字典 (城市名: 智联城市代码)
    target_cities = {
        # ================= 一线城市 (4个) =================
        #"北京": "jl530",
        "上海": "jl538",
        #"广州": "jl763",
        #"深圳": "jl765",

        # ================= 新一线城市 (15个) =================
        #"成都": "jl801",
        #"杭州": "jl653",
        #"重庆": "jl551",
        #"武汉": "jl736",
        #"西安": "jl854",
        #"苏州": "jl703",
        #"南京": "jl702",
        #"长沙": "jl749",
        #"天津": "jl531",
        #"郑州": "jl719", # 注：719通常为大连，郑州请自行核对，此处为示例格式
        #"东莞": "jl764",
        #"青岛": "jl705",
        #"昆明": "jl871",
        #"宁波": "jl654",
        #"合肥": "jl664",

        # ================= 核心二线城市 (30个) =================
        # 下面为你列出二线城市名单，你可以根据需要获取代码并填入：
        # 无锡、厦门、福州、济南、沈阳、大连、南昌、哈尔滨、长春、泉州、
        # 温州、贵阳、南宁、石家庄、太原 (jl582周边)、南通、金华、珠海、常州、嘉兴、
        # 保定、徐州、绍兴、中山、惠州、兰州、临沂、潍坊、烟台、扬州。
        
        # 示例填入法：
        # "大连": "jl719", 
        # "厦门": "jl682",
    }
    
    try:
        # 2. 遍历城市列表，依次启动爬虫
        # 2. 遍历城市字典，依次启动爬虫
        for city_name, city_code in target_cities.items():
            print(f"\n>>> 步骤 1: 启动网络爬虫 (spider.py)，目标城市 -> {city_name} ({city_code})")
            
            # 传给爬虫的是代码 (city_code)
            subprocess.run(['python', 'spider.py', city_code], check=True)
            
            print(f"⏳ {city_name} 抓取完毕，系统休眠 10 秒后开启下一个城市...")
            time.sleep(10)
        
        # 3. 所有城市的数据都抓进数据库后，统一启动一次数据清洗与去重！
        print("\n>>> 步骤 2: 所有城市抓取完毕，启动数据清洗与去重引擎 (clean.py)...")
        subprocess.run(['python', 'clean.py'], check=True)
        
        print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ✅ 本轮全国数据更新流水线完美收工！")
        
    except subprocess.CalledProcessError as e:
        print(f"\n❌ 流水线执行异常中断，请检查报错日志！退出码: {e.returncode}")


def main():
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ⚙️ 自动化调度服务已启动，正在后台挂机监听...")
    print("💡 提示：保持此窗口不关，系统将按计划自动运行。\n")
    
    print(">>> ⚡ 首次启动：立即触发一次全量流水线执行！")
    job_pipeline()
    
    # 创建阻塞型调度器
    scheduler = BlockingScheduler()
    
    # =========================================================================
    # 🎯 调度策略配置区 (注意：同一时间建议只放开一种模式，其他的用 # 注释掉)
    # =========================================================================
    
    # 🔴 模式一：高频测试/答辩演示模式 (间隔执行)
    # 逻辑：每隔 3 分钟跑一次。适合你现在调试代码，或者答辩时向老师快速演示系统的自动化能力。
    scheduler.add_job(job_pipeline, 'interval', minutes=3)

    # 🔵 模式二：服务器生产模式 (每日定时)
    # 逻辑：每天凌晨 2点30分 准时执行。这是真实企业最常用的模式，趁着半夜没人在用系统，偷偷爬取和清洗数据。
    # scheduler.add_job(job_pipeline, 'cron', hour=2, minute=30)

    # 🟢 模式三：工作日作息模式 (特定星期与时段)
    # 逻辑：每周一到周五（mon-fri），在早晨 8:00 和 晚上 20:00 各跑一次。周末系统彻底休息，不抓数据。
    # scheduler.add_job(job_pipeline, 'cron', day_of_week='mon-fri', hour='8,20', minute=0)

    # 🟠 模式四：低频长线模式 (小时级间隔)
    # 逻辑：每隔 4 个小时跑一次。适合数据更新频率中等，且不想给目标网站（智联招聘）造成太大访问压力的场景。
    # scheduler.add_job(job_pipeline, 'interval', hours=4)
    
    # =========================================================================

    try:
        print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ⏳ 首轮执行完毕，系统已进入定时挂机模式...")
        # 开始启动调度引擎，进入挂机模式
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        print("\n调度服务已安全退出。")


if __name__ == '__main__':
    try:
        # 只有在直接运行此脚本时，才调用主函数启动流水线
        main()
    except KeyboardInterrupt:
        # 捕获你在 PyCharm 终端按下 Ctrl + C 或者点击停止按钮时的中断信号
        print("\n[系统提示] 接收到手动中断指令，自动化数据流水线已安全关闭。")