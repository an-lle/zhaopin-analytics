import asyncio
import sqlite3
from playwright.async_api import async_playwright


def setup_database():
    conn = sqlite3.connect('quotes_data.db')
    cursor = conn.cursor()
    cursor.execute('''
                   CREATE TABLE IF NOT EXISTS quotes
                   (
                       id
                       INTEGER
                       PRIMARY
                       KEY
                       AUTOINCREMENT,
                       text
                       TEXT,
                       author
                       TEXT,
                       tags
                       TEXT
                   )
                   ''')
    conn.commit()
    return conn, cursor


async def main():
    conn, cursor = setup_database()
    print("数据库已连接，表已就绪。")

    MAX_PAGES = 10  # 你可以改成任意你想爬的页数
    current_page = 1

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        try:
            # 访问首页
            await page.goto('http://quotes.toscrape.com/', timeout=30000)

            while current_page <= MAX_PAGES:
                print(f"\n--- 正在爬取第 {current_page} 页 ---")

                # 明确等待这一页的 .quote 元素处于可见状态
                await page.wait_for_selector('.quote', state='visible')

                quotes_locators = await page.locator('.quote').all()
                print(f"本页共找到 {len(quotes_locators)} 条名言，正在提取...")

                for quote in quotes_locators:
                    text = await quote.locator('.text').inner_text()
                    author = await quote.locator('.author').inner_text()

                    tags_elements = await quote.locator('.tags .tag').all()
                    tags_list = [await tag.inner_text() for tag in tags_elements]
                    tags_str = ", ".join(tags_list)

                    cursor.execute('''
                                   INSERT INTO quotes (text, author, tags)
                                   VALUES (?, ?, ?)
                                   ''', (text, author, tags_str))

                conn.commit()
                print(f"第 {current_page} 页数据已入库。")

                # 判断是否还要继续
                if current_page >= MAX_PAGES:
                    print(f"\n已达到设定的最大爬取页数 ({MAX_PAGES})，准备结束。")
                    break

                # 翻页核心优化
                next_button = page.locator('li.next > a')

                if await next_button.count() > 0:
                    print("发现下一页按钮，正在点击并等待跳转...")
                    # 【重点修复】：使用 expect_navigation 强行等待页面发生跳转
                    async with page.expect_navigation(wait_until="domcontentloaded"):
                        await next_button.click()

                    current_page += 1
                else:
                    print("\n没有下一页了，已到达最后一页。")
                    break

        except Exception as e:
            print(f"爬取过程中发生报错: {e}")

        finally:
            await browser.close()
            conn.close()
            print("浏览器和数据库连接已安全关闭。")


if __name__ == '__main__':
    asyncio.run(main())