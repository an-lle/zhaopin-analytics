# 招聘数据可视化大屏 (zhaopin-viz)

基于 Vue 3 + Vite + ECharts 的招聘数据可视化大屏，搭配 Python Flask 后端提供数据 API。

## 技术栈

- **前端**：Vue 3 (Composition API) + Vue Router + Axios + ECharts 6
- **构建**：Vite 8
- **后端**：Python Flask（需单独启动，默认 `127.0.0.1:5000`）

## 功能

- `/` — 数据可视化大屏：学历占比、薪资分布、全国热力地图、企业排行、词云、岗位类别、经验要求共 7 张图表
- `/chat` — AI 数据分析助手：支持文本 + 图片提问，对接大模型接口

## 启动

```bash
npm install
npm run dev
```

确保 Python 后端 API 已在 `127.0.0.1:5000` 运行。
