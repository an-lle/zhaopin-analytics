import asyncio

from playwright.async_api import async_playwright


async def main():
    # 启动 playwright 上下文
    async with async_playwright() as p:
        # 启动 Chromium 浏览器 (headless=False 可以看到浏览器界面的操作)
        browser = await p.chromium.launch(
            headless=False,
            #channel="chrome",
            proxy={
                'server': 'http://127.0.0.1:7897'
            }
        )

        # 创建一个独立的浏览器上下文
        context = await browser.new_context()

        # 打开一个新标签页
        page = await context.new_page()

        # 访问目标网站 (自动等待网络空闲)
        # 把那行代码替换成这句
        await page.goto('https://shitjournal.org/')

        # 提取页面标题
        title = await page.title()
        text = await page.text_content('body')
        print(f"页面标题是: {title}")
        print(f"页面内容是: {text}")

        # 截取全页面长图
        await page.screenshot(path='playwright_screenshot.png', full_page=True)

        # 关闭浏览器
        await browser.close()


# 运行异步主函数
asyncio.run(main())