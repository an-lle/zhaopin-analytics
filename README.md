# Zhaopin Analytics

跨平台招聘数据分析与可视化平台，为 CS/AI 应届毕业生提供经过验证的真实岗位情报。

## 功能

- **跨平台爬虫** — Selenium 驱动的智联招聘爬虫，覆盖 30+ 城市，反检测
- **数据清洗 Pipeline** — 薪资解析（正则匹配）、岗位去重（自连接 SQL）、僵尸岗位识别
- **可视化大屏** — Vue 3 + ECharts 交互式仪表盘（饼图、柱状图、折线图、词云、玫瑰图、中国热度图），支持下钻
- **AI 对话** — 智谱 AI (GLM-4-Plus) function calling，自然语言 → SQL → 图表，SSE 流式返回

## 技术栈

| 层 | 技术 |
|------|------|
| 爬虫 | Python Selenium + BeautifulSoup4 + ChromeDriver |
| 后端 | Python Flask + PyMySQL + APScheduler |
| 前端 | Vue 3 + Vite + ECharts + Axios |
| AI | 智谱 AI GLM-4-Plus + Function Calling |
| 数据库 | MySQL |

## 快速开始

### 1. 环境准备

```bash
pip install -r requirements.txt
```

安装 MySQL，创建数据库 `zhaopin`：

```sql
CREATE DATABASE zhaopin;
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入你的 ZhipuAI API Key 和 MySQL 密码
```

### 3. 初始化数据表并启动爬虫

```bash
python spider.py    # 爬取智联招聘数据
python clean.py     # 清洗和去重
```

### 4. 启动后端

```bash
python app.py       # Flask API 服务，端口 5000
```

### 5. 启动前端

```bash
cd zhaopin-viz
npm install
npm run dev
```

### 定时任务

```bash
python auto_pipeline.py   # APScheduler 定时执行 爬虫 → 清洗 流水线
```

## 项目结构

```
├── spider.py              # Selenium 爬虫（30+城市支持）
├── clean.py               # 数据清洗与去重
├── auto_pipeline.py       # 定时调度器
├── app.py                 # Flask API（12个端点 + SSE流式AI对话）
├── requirements.txt       # Python 依赖
├── map_names.json         # 中国省份城市映射
├── chromedriver.exe       # ChromeDriver
├── zhaopin-viz/           # Vue 3 前端
│   ├── src/views/
│   │   ├── Dashboard.vue  # 数据大屏
│   │   ├── Chat.vue       # AI 对话界面
│   │   └── Search.vue     # 岗位搜索
│   └── src/components/    # ECharts 图表组件
└── 论文图表.md             # 系统架构图（Mermaid）
```

## API 端点

| 端点 | 说明 |
|------|------|
| `GET /api/core-metrics` | 核心指标（总职位、均薪、公司数） |
| `GET /api/edu-stats` | 学历要求占比 |
| `GET /api/salary-stats` | 各学历平均薪资对比 |
| `GET /api/wordcloud-stats` | 职位关键词词云 |
| `GET /api/company-scale-stats` | 公司规模分布 |
| `GET /api/map-stats` | 全国地域分布热力图 |
| `GET /api/job-category-stats` | 15 大行业分类统计 |
| `GET /api/top-companies` | 招聘 Top 10 公司 |
| `GET /api/exp-stats` | 经验要求分布 |
| `GET /api/province-list` | 省份筛选列表 |
| `GET /api/search-jobs` | 多条件岗位搜索（分页） |
| `GET /api/drill-down` | 图表下钻（公司/岗位详情） |
| `POST /api/llm-chat` | AI 对话（非流式，兼容旧版） |
| `POST /api/llm-chat/stream` | AI 对话（SSE 流式 + 图表生成） |
| `POST /api/llm-chat/clear` | 清空对话会话 |
| `POST /api/llm-chat/restore` | 恢复对话历史 |
| `POST /api/upload-bg` | 自定义背景图片上传 |

## License

MIT
