# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

智联招聘数据可视化分析平台。通过 Selenium 爬取智联招聘岗位数据，存入 MySQL，前端以 Vue 3 + ECharts 大屏展示，并集成智谱 AI (ZhipuAI) 提供自然语言数据查询对话。

## 常用命令

```bash
# 后端 Flask API (端口 5000, debug 热重载)
python app.py

# 前端开发服务器 (在 zhaopin-viz/ 目录下)
cd zhaopin-viz && npm run dev

# 前端生产构建
cd zhaopin-viz && npm run build

# 手动运行爬虫 (可选传城市代码，不传则交互式选择)
python spider.py jl530    # 上海

# 手动运行数据清洗 + 去重
python clean.py

# 自动化定时调度流水线 (爬虫 + 清洗)
python auto_pipeline.py

# 安装 Python 依赖
pip install -r requirements.txt
```

## 架构概览

### 数据流

```
spider.py ──(Selenium 爬取)──> MySQL (zhaopin.recruitment_data)
                                    │
clean.py ──(薪资解析/去重)──> MySQL (填充 min_salary/max_salary/avg_salary)
                                    │
auto_pipeline.py ──(APScheduler 定时调度 spider + clean)
                                    │
app.py ──(Flask API 查询)──> Vue 3 前端 (ECharts 渲染 + AI 对话)
```

### 后端 (`app.py`)

Flask API 服务器，使用 SSE 流式响应处理 LLM 对话。核心设计：
- **数据库**: MySQL `zhaopin` 库，`recruitment_data` 表含字段 `id, job_title, salary, requirements, company_name, company_tags, min_salary, max_salary, avg_salary`
- **LLM 集成**: ZhipuAI，文本模型 `glm-4-plus`，视觉模型 `glm-4v`。LLM 通过 function calling 执行 SQL 和生成图表（代码层有正则兜底拦截泄露的 SQL Markdown 代码块）
- **省份筛选**: `PROVINCE_TO_CITIES` 字典维护全国省份→城市映射，按 `requirements` 字段 LIKE 匹配
- **薪资规则**: 大模型查询必须用 `avg_salary` 字段（纯数字），禁用 `salary` 字段（原始文本）
- **会话管理**: SSE 流式接口 (`/api/llm-chat/stream`) 支持多会话上下文，最多保留 20 轮历史；同时保留旧版非流式接口 (`/api/llm-chat`) 以兼容

### 数据管道

- **`spider.py`**: Selenium + ChromeDriver 爬取智联招聘搜索结果页（每城市前 5 页），支持 30 个城市代码，通过命令行参数 `python spider.py <city_code>` 传入
- **`clean.py`**: pandas 读取全表 → 从 `salary` 字段解析出 `min_salary / max_salary / avg_salary`（处理 千/K/万 单位）→ 批量 UPDATE 回写 → 按 company_name + job_title 去重保留最早记录
- **`auto_pipeline.py`**: APScheduler 阻塞调度器，遍历城市字典依次爬取 → 统一清洗。当前配置为**每 3 分钟一次**（演示模式），代码中有 4 种调度模式注释供切换

### 前端 (`zhaopin-viz/`)

Vue 3 + Vue Router + ECharts 6 + Vite 8：
- **路由**: `/` Dashboard 数据大屏，`/search` 岗位搜索，`/chat` AI 助手
- **Dashboard**: 学历占比饼图、薪资对比柱状图、核心指标卡片、词云、公司规模玫瑰图、全国热力地图、行业分类、Top 10 公司、经验分布，均支持省份筛选联动和下钻
- **Chat**: SSE 流式接收 LLM 回复，支持图表内嵌渲染 (`ChatChart.vue`)
- **背景图片**: Dashboard 支持自定义背景上传，存储到 `zhaopin-viz/public/bg/`

### 环境变量 (`.env`)

- `ZHIPUAI_API_KEY` — 智谱 AI API 密钥
- `DB_PASSWORD` — MySQL 密码

### 注意事项

- ChromeDriver 放在项目根目录 `chromedriver.exe`，与 Chrome 版本匹配
- `1.py` 是独立的 IMAPS 伪装蜜罐脚本，不属于本平台数据流
- 数据库配置在 `app.py` / `clean.py` / `spider.py` 中各自硬编码（均连本地 `zhaopin` 库），修改时需三处同步
- `requirements.txt` 缺少 `selenium`, `beautifulsoup4`, `pandas`, `apscheduler` — 跑爬虫/清洗/调度前需手动安装
- 前端直接请求 `http://127.0.0.1:5000`，Vite 未配置代理，开发时需确保 Flask 后端已启动
