# HydraAI

> 全自动 AI 内容生产系统 —— 每天一条精品情报，裂变三个平台内容，一键审批。

HydraAI 从全球 AI 圈多维度抓取前沿情报，经大模型深度加工后，自动裂变为微信公众号长文、小红书图文笔记、抖音短视频脚本三种形态。通过本地 Web 看板一键审批后，手动复制到各平台发布。

**核心策略：** 小红书 + 抖音做流量入口 → 引流到公众号 → 私域沉淀 → 变现

## 功能特性

- 🔍 **多维情报采集** — arXiv 论文、GitHub Trending、Product Hunt 自动抓取
- 🧠 **智能过滤** — 关键词粗筛 + LLM 五维评分（重要性/新颖性/争议性/变现力/时效性）
- ✍️ **一源三态裂变** — 同一条情报自动生成公众号长文、小红书图文、抖音脚本
- 📱 **本地审批看板** — 手机访问 Web 页面，30 秒完成审批
- ⚡ **零依赖启动** — 只需 Python + MiMo API Key，无需数据库/Redis

## 架构

```
爬虫 (httpx)           JSON 文件存储         LLM 加工 (MiMo)
arXiv ──┐             ┌─ event_cards.json    ┌─ 五维评分
GitHub ─┤─→ 规则过滤 ─→│                      │─→ 选题 → 深化 → 三态裂变
PH ─────┘             └─ daily_content.json   └─ 自评修正
                              │
                        FastAPI 审批看板
                     ┌─────────┼─────────┐
                   公众号     小红书     抖音
                  (长文)    (图文卡片)  (口播脚本)
```

## 快速开始

### 1. 安装

```bash
git clone https://github.com/Crush0321/HydraAI.git
cd HydraAI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. 配置

```bash
cp .env.example .env
```

编辑 `.env`，填入 MiMo API Key：

```bash
HYDRA_MIMO_API_KEY=你的MiMo API Key
```

### 3. 启动

```bash
./run.sh
```

打开浏览器访问 `http://localhost:8000`。

### 4. 使用

点击页面上的 **「▶️ 立即运行 Pipeline」** 按钮，系统会：

1. 从 arXiv / GitHub / Product Hunt 抓取最新 AI 情报
2. 用 LLM 给每条情报打分（五维评分）
3. 选出最高分的 1 条，生成三个平台的内容
4. 展示在审批页面上供你审阅

审阅后点「✅ 通过」，内容就生成好了，复制粘贴到各平台发布即可。

## 技术栈

| 组件 | 技术 | 说明 |
|------|------|------|
| API 服务 | FastAPI + Jinja2 | Web 审批看板 |
| 爬虫 | httpx | HTTP 请求抓取 |
| LLM | MiMo-v2.5-pro | OpenAI 兼容接口 |
| 存储 | JSON 文件 | 零依赖，data/ 目录 |
| 配置 | Pydantic Settings | .env 环境变量 |

## 项目结构

```
hydraai/
├── config.py           # 配置 (MiMo API Key)
├── storage.py          # JSON 文件读写
├── main.py             # FastAPI 入口
├── crawlers/
│   ├── base.py         # 爬虫基类
│   ├── arxiv.py        # arXiv 论文
│   ├── github.py       # GitHub Trending
│   └── producthunt.py  # Product Hunt
├── filters/
│   └── l1_filter.py    # 关键词 + 来源权重过滤
├── llm/
│   ├── client.py       # MiMo API 客户端
│   ├── scorer.py       # 五维评分
│   ├── pipeline.py     # 内容加工流水线
│   └── prompts.py      # Prompt 模板
├── dashboard/
│   ├── routes.py       # API 路由 + Pipeline 触发
│   └── templates/      # Web 页面模板
└── static/style.css    # 样式

data/                   # 运行时数据 (自动生成)
├── event_cards.json    # 情报卡片
└── daily_content.json  # 生成的内容
```

## 开发

```bash
# 运行测试
python -m pytest tests/ -v

# 手动触发 Pipeline
curl http://localhost:8000/run

# 查看数据
cat data/event_cards.json | python -m json.tool
cat data/daily_content.json | python -m json.tool
```

## 开发进度

### 2026-06-28 完成

- [x] 项目架构设计（5 个子系统）
- [x] 精简为零依赖 MVP（移除 SQLite/Redis/Celery/Server酱）
- [x] 三个爬虫：arXiv ✅、GitHub ✅、Product Hunt（RSS 无 AI 内容，待修复）
- [x] L1 规则过滤（50+ AI 关键词 + 来源权重）
- [x] LLM 五维评分（MiMo-v2.5-pro）
- [x] 内容加工流水线（选题→深化→三态裂变→自评修正）— JSON 解析已修复
- [x] 本地 Web 审批看板（首页 + 审批页 + 一键操作）
- [x] 15 个单元测试全部通过

### 待完成

- [ ] 公众号/小红书/抖音自动发布
- [ ] 定时调度（APScheduler 或 cron）
- [ ] Product Hunt 爬虫修复（RSS 源不稳定）
- [ ] 视频自动生成（TTS + FFmpeg）
- [ ] 数据分析 + 变现模块

## 文档

- [设计文档](docs/superpowers/specs/2026-06-28-hydraai-mvp-design.md)

## 许可证

MIT License
