import asyncio
import sqlite3
from playwright.async_api import async_playwright


# ================= 1. 数据库配置 =================
def setup_database():
    """初始化 SQLite 数据库和表"""
    conn = sqlite3.connect('zhaopin_data.db')
    cursor = conn.cursor()
    # 修复了排版，让 SQL 语句更紧凑易读
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_title TEXT,
            salary TEXT,
            company TEXT,
            location TEXT
        )
    ''')
    conn.commit()
    return conn, cursor


# ================= 2. 主爬虫逻辑 =================
async def main():
    conn, cursor = setup_database()
    print("✅ 数据库已连接，'jobs' 表已就绪。")

    MAX_PAGES = 50  # 设置你要爬取的总页数 (测试建议先写 3)
    current_page = 1

    async with async_playwright() as p:
        # 【反爬策略 1】：隐藏 WebDriver 自动化特征
        browser = await p.chromium.launch(
            headless=False,  # False 方便你观察浏览器行为并手动处理弹窗
            args=['--disable-blink-features=AutomationControlled']
        )

        # 【反爬策略 2】：伪造真实用户的 User-Agent 和屏幕分辨率
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={'width': 1366, 'height': 768}
        )

        # 【反爬策略 3】：修改底层 JS 变量，防止被智联的安全系统秒杀
        await context.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

        page = await context.new_page()

        try:
            print(f"🚀 正在打开智联招聘...")
            await page.goto('https://www.zhaopin.com/sou/jl489', timeout=60000)

            # ⚠️ 【极其重要的人工干预时间】 ⚠️
            print("\n⏳ 等待 12 秒... 如果页面弹出登录框，请手动【关闭它】或【扫码登录】！")
            await page.wait_for_timeout(10000)

            while current_page <= MAX_PAGES:
                print(f"\n--- 📖 正在爬取第 {current_page} 页 ---")

                # 1. 确保当前页的职位列表已经渲染出来
                try:
                    await page.locator('.joblist-box__item').first.wait_for(state='visible', timeout=15000)
                except Exception:
                    print("❌ 未找到职位列表！可能是被滑块拦截了，或者你没关掉登录弹窗。")
                    break

                # 2. 拿到本页所有的职位卡片
                job_cards = await page.locator('.joblist-box__item').all()
                print(f"👀 本页共扫描到 {len(job_cards)} 个职位，正在逐一提取入库...")

                for card in job_cards:
                    try:
                        # 3. 核心提取逻辑
                        job_title = await card.locator('.jobinfo__name').inner_text()
                        salary = await card.locator('.jobinfo__salary').inner_text()
                        company = await card.locator('.companyinfo__name').inner_text()

                        # 地点在第一个 jobinfo__other-info-item 下的 span 里面
                        location_locator = card.locator('.jobinfo__other-info-item').first.locator('span')
                        location = await location_locator.inner_text()

                        print(f"  ➜ 提取成功: {job_title[:10]}... | {salary} | {company[:10]}... | {location}")

                        # 4. 存入 SQLite 数据库
                        cursor.execute('''
                            INSERT INTO jobs (job_title, salary, company, location)
                            VALUES (?, ?, ?, ?)
                        ''', (job_title, salary, company, location))

                    except Exception as e:
                        continue

                # 提交数据库事务
                conn.commit()
                print(f"💾 第 {current_page} 页数据已成功保存到数据库。")

                # 【修复核心点】：这里判断如果达到最大页数，就退出循环。
                if current_page >= MAX_PAGES:
                    print(f"\n🎉 已达到设定的最大爬取页数 ({MAX_PAGES})，准备结束任务。")
                    break


                # ================= 开始处理翻页 =================
                print("⏬ 正在向下滚动页面，加载底部翻页组件...")
                # 模拟鼠标滚轮滑动到底部
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(2000)  # 停顿2秒，等到底部元素渲染出来

                # 尝试多种常见的“下一页”定位方式
                next_button = page.locator('button:has-text("下一页"), a:has-text("下一页"), button.btn-next, .soupager__btn').last

                # 检查下一页按钮是否存在
                if await next_button.count() > 0:
                    is_disabled = await next_button.get_attribute('disabled')
                    class_name = await next_button.get_attribute('class') or ""

                    if is_disabled is not None or 'disabled' in class_name:
                        print("\n⛔ 下一页按钮变灰了，说明已经到达最后一页。")
                        break

                    print("⏭️ 发现下一页按钮！准备翻页，模拟真人休息 3 秒...")
                    await page.wait_for_timeout(1000)

                    # 点击下一页并等待网络空闲
                    # 智联现在的翻页可能是无刷新的 Ajax 局部更新，所以如果 expect_navigation 报错超时，
                    # 后续我们可以把它换成简单的 await next_button.click(force=True) + await page.wait_for_timeout(3000)
                    try:
                        async with page.expect_navigation(wait_until="domcontentloaded", timeout=15000):
                            await next_button.click(force=True)
                    except Exception:
                        print("⚠️ 页面未发生完全跳转(可能是局部刷新)，继续提取下一页...")
                        await next_button.click(force=True)
                        await page.wait_for_timeout(3000) # 等待局部刷新完成

                    current_page += 1
                else:
                    print("\n⛔ 页面滚动到底部后，依然没有找到下一页按钮，爬取结束。")
                    break

        except Exception as e:
            print(f"🚨 爬取过程中发生意外报错: {e}")

        finally:
            await browser.close()
            conn.close()
            print("🛑 浏览器已关闭，数据库连接已断开，所有任务安全结束。")


if __name__ == '__main__':
    asyncio.run(main())