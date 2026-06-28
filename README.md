# HydraAI

> 全自动矩阵式 AI 内容生产与分发系统 —— 每天一条精品情报，裂变三个平台内容，一键审批自动发布。

HydraAI 从全球 AI 圈多维度抓取前沿情报，经大模型深度加工后，自动裂变为微信公众号长文、小红书图文笔记、抖音短视频脚本三种形态，通过手机端一键审批后发布到各平台。

**核心策略：** 小红书 + 抖音做流量入口 → 引流到公众号 → 私域沉淀 → 变现

## 功能特性

- 🔍 **多维情报采集** — arXiv 论文、GitHub Trending、Product Hunt、Twitter/X、Reddit 等 6 大维度自动抓取
- 🧠 **三级漏斗过滤** — 规则粗筛 → LLM 五维评分 → 语义聚类去重，每天精选最有价值的 1 条情报
- ✍️ **一源三态裂变** — 同一条情报自动生成公众号深度长文、小红书图文卡片、抖音口播脚本
- 📱 **手机一键审批** — 响应式 Web 看板，30 秒完成审批（通过 / 修改 / 跳过）
- 📡 **自动发布** — 审批通过后自动发布到微信公众号（小红书/抖音二期支持）
- ⏰ **全自动调度** — Celery 定时任务，无需人工干预，每天自动运行

## 系统架构

```
┌─────────────────────────────────────────────────┐
│              情报抓取层 (Scrapy + Playwright)       │
│   arXiv · GitHub · Product Hunt · Twitter · ...   │
└──────────────────────┬──────────────────────────┘
                       │ 事件卡片
                       ▼
┌─────────────────────────────────────────────────┐
│           LLM 内容加工引擎 (MiMo-v2.5-pro)        │
│    选题 → 深度理解 → 三态裂变 → 自评修正             │
└──────────────────────┬──────────────────────────┘
                       │ 三条待审内容
                       ▼
┌─────────────────────────────────────────────────┐
│            人机协同审批 (FastAPI + Jinja2)          │
│         手机 Web 页面 · 30 秒一键审批               │
└──────────────────────┬──────────────────────────┘
                       │ 已审批内容
                       ▼
┌─────────────────────────────────────────────────┐
│           多平台自动分发 (公众号 API)                │
└─────────────────────────────────────────────────┘
```

## 技术栈

| 层级 | 技术 |
|------|------|
| 语言 | Python 3.11+ |
| 爬虫 | Scrapy + Playwright |
| API 服务 | FastAPI + Jinja2 |
| 任务调度 | Celery + Redis |
| 数据库 | SQLite (SQLAlchemy ORM) |
| LLM | MiMo-v2.5-pro (OpenAI 兼容接口) |
| 通知 | Server酱 (微信推送) |
| 发布 | 微信公众号 API |

## 快速开始

### 1. 环境要求

- Python 3.11+
- Redis 6.0+
- Ubuntu 22.04+ (推荐)

### 2. 安装

```bash
git clone https://github.com/Crush0321/HydraAI.git
cd HydraAI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

### 3. 配置

```bash
cp .env.example .env
```

编辑 `.env` 填入以下必要配置：

| 变量 | 说明 | 获取方式 |
|------|------|---------|
| `HYDRA_MIMO_API_KEY` | MiMo 大模型 API Key | 小米大模型开放平台 |
| `HYDRA_WECHAT_APP_ID` | 微信公众号 AppID | 微信公众平台 → 开发 → 基本配置 |
| `HYDRA_WECHAT_APP_SECRET` | 微信公众号 AppSecret | 同上 |
| `HYDRA_SERVERCHAN_KEY` | Server酱 推送 Key | [sct.ftqq.com](https://sct.ftqq.com/) |

### 4. 启动

```bash
# 安装并启动 Redis
sudo apt install redis-server -y
sudo systemctl start redis-server

# 一键启动
chmod +x run.sh
./run.sh
```

启动后访问 `http://localhost:8000` 验证服务运行。

### 5. 日常使用

系统每天自动运行：

| 时间 | 任务 |
|------|------|
| 08:00 / 20:00 | 抓取 arXiv 论文 |
| 每 4 小时 | 抓取 GitHub Trending |
| 09:00 / 21:00 | 抓取 Product Hunt |
| 10:00 | LLM 内容加工 → 推送审批通知 |

收到手机通知后，点击链接进入审批页面，查看三个平台的内容预览，点击「通过」即可自动发布。

## 项目结构

```
hydraai/
├── config.py              # 全局配置 (Pydantic Settings)
├── database.py            # 数据库引擎
├── models.py              # 数据模型 (EventCard, Content)
├── celery_app.py          # Celery 应用配置
├── tasks.py               # Celery 任务定义
├── main.py                # FastAPI 入口
├── crawlers/
│   ├── base.py            # 爬虫基类 (去重 + 持久化)
│   ├── arxiv.py           # arXiv API 爬虫
│   ├── github.py          # GitHub Trending 爬虫
│   └── producthunt.py     # Product Hunt RSS 爬虫
├── filters/
│   └── l1_filter.py       # L1 规则过滤 (关键词 + 来源权重)
├── llm/
│   ├── client.py          # MiMo API 客户端
│   ├── scorer.py          # L2 五维评分
│   ├── pipeline.py        # 内容加工流水线
│   └── prompts.py         # Prompt 模板
├── notify/
│   └── serverchan.py      # Server酱 推送通知
├── publishers/
│   └── wechat.py          # 微信公众号发布
├── dashboard/
│   ├── routes.py          # 审批 API 路由
│   └── templates/         # 审批页面模板
└── static/
    └── style.css          # 移动端样式
```

## 开发

### 运行测试

```bash
source .venv/bin/activate
python -m pytest tests/ -v
```

### 手动触发任务

```bash
# 触发爬虫
celery -A hydraai.celery_app call hydraai.tasks.crawl_arxiv
celery -A hydraai.celery_app call hydraai.tasks.crawl_github
celery -A hydraai.celery_app call hydraai.tasks.crawl_producthunt

# 触发内容加工
celery -A hydraai.celery_app call hydraai.tasks.run_daily_pipeline
```

### 查看日志

```bash
tail -f celery_worker.log   # Worker 日志
tail -f celery_beat.log     # 调度日志
```

## 开发路线

- [x] Phase 1 · MVP — 情报抓取 + LLM 加工 + 审批看板 + 公众号发布
- [ ] Phase 2 · 扩展 — 补全 6 维度信息源 + 小红书/抖音自动化发布
- [ ] Phase 3 · 进阶 — 视频自动生成 (TTS + FFmpeg) + 数据分析 + 变现模块

## 文档

- [部署指南](docs/deployment.md) — 完整的服务器部署步骤
- [设计文档](docs/superpowers/specs/2026-06-28-hydraai-mvp-design.md) — 系统架构设计
- [实施计划](docs/superpowers/plans/2026-06-28-hydraai-mvp.md) — 开发任务清单

## 许可证

MIT License
