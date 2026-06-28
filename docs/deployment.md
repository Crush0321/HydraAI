# HydraAI MVP 部署指南

## 1. 环境要求

| 组件 | 最低版本 | 说明 |
|------|---------|------|
| Python | 3.11+ | 推荐 3.13 |
| Redis | 6.0+ | Celery 消息队列 |
| Ubuntu | 22.04+ | 部署服务器 |

## 2. 部署步骤

### 2.1 克隆代码

```bash
cd /opt
git clone https://github.com/Crush0321/HydraAI.git
cd HydraAI
```

### 2.2 创建虚拟环境

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

### 2.3 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填入以下配置：

```bash
# MiMo LLM API（必填）
HYDRA_MIMO_API_KEY=你的MiMo API Key
HYDRA_MIMO_API_BASE=https://api.mimo.ai/v1
HYDRA_MIMO_MODEL=mimo-v2.5-pro

# 微信公众号（必填，用于自动发布）
HYDRA_WECHAT_APP_ID=你的公众号AppID
HYDRA_WECHAT_APP_SECRET=你的公众号AppSecret

# Server酱（必填，用于手机审批通知）
HYDRA_SERVERCHAN_KEY=你的Server酱Key

# 数据库（默认即可）
HYDRA_DATABASE_URL=sqlite:///./hydraai.db

# Redis（默认即可）
HYDRA_REDIS_URL=redis://localhost:6379/0
```

### 2.4 获取所需 API Key / 密钥

#### MiMo API Key

1. 访问小米大模型开放平台
2. 注册账号并创建应用
3. 获取 API Key
4. 填入 `.env` 的 `HYDRA_MIMO_API_KEY`

#### 微信公众号 AppID / AppSecret

1. 登录 [微信公众平台](https://mp.weixin.qq.com/)
2. 进入「开发 → 基本配置」
3. 获取 AppID 和 AppSecret
4. **注意：需要已认证的服务号才能使用发布 API**
5. 在「开发 → 基本配置 → IP 白名单」中添加服务器公网 IP

#### Server酱 Key（手机审批通知）

1. 访问 [sct.ftqq.com](https://sct.ftqq.com/)
2. 微信扫码登录
3. 获取 SendKey
4. 填入 `.env` 的 `HYDRA_SERVERCHAN_KEY`
5. 关注「方糖」公众号即可收到推送

### 2.5 安装 Redis

```bash
# Ubuntu
sudo apt update
sudo apt install redis-server -y
sudo systemctl enable redis-server
sudo systemctl start redis-server

# 验证
redis-cli ping
# 应返回 PONG
```

### 2.6 一键启动

```bash
chmod +x run.sh
./run.sh
```

启动脚本会自动：
1. 检查 `.env` 是否存在
2. 安装依赖
3. 启动 Redis（如果未运行）
4. 初始化数据库
5. 启动 Celery Worker（后台）
6. 启动 Celery Beat 定时调度（后台）
7. 启动 FastAPI 服务器（前台，端口 8000）

### 2.7 验证部署

```bash
# 检查 FastAPI 是否运行
curl http://localhost:8000/
# 应返回: {"status":"ok","message":"HydraAI is running"}

# 检查 Celery Worker 是否运行
celery -A hydraai.celery_app inspect ping

# 检查数据库是否初始化
ls -la hydraai.db
```

## 3. 使用流程

### 3.1 日常自动化流程

```
每天自动运行:
  08:00 / 20:00  →  arXiv 论文抓取
  每 4 小时       →  GitHub Trending 抓取
  09:00 / 21:00  →  Product Hunt 抓取
  10:00          →  LLM 内容加工 Pipeline
                  →  推送审批通知到手机
```

### 3.2 手动审批

1. 手机收到 Server酱 推送通知
2. 点击通知中的审批链接
3. 浏览器打开审批页面（手机适配）
4. 查看三个平台的内容预览
5. 点击「✅ 通过」→ 自动发布到公众号
6. 或点击「❌ 跳过」→ 今天不发

### 3.3 手动触发

```bash
# 手动触发爬虫
celery -A hydraai.celery_app call hydraai.tasks.crawl_arxiv
celery -A hydraai.celery_app call hydraai.tasks.crawl_github
celery -A hydraai.celery_app call hydraai.tasks.crawl_producthunt

# 手动触发内容加工
celery -A hydraai.celery_app call hydraai.tasks.run_daily_pipeline

# 查看任务状态
celery -A hydraai.celery_app inspect active
celery -A hydraai.celery_app inspect scheduled
```

### 3.4 访问审批页面

```
http://你的服务器IP:8000/review/{card_id}
```

card_id 可以从 Server酱 推送的通知链接中获取，或通过 API 查询：

```bash
# 查看数据库中的事件卡片
sqlite3 hydraai.db "SELECT id, title, total_score, status FROM event_cards ORDER BY id DESC LIMIT 10;"
```

## 4. 目录结构

```
HydraAI/
├── .env                    # 环境变量（不要提交到 git）
├── .env.example            # 环境变量模板
├── hydraai.db              # SQLite 数据库
├── celery_worker.log       # Celery Worker 日志
├── celery_beat.log         # Celery Beat 日志
├── hydraai/                # 源代码
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   ├── celery_app.py
│   ├── tasks.py
│   ├── main.py
│   ├── crawlers/
│   ├── filters/
│   ├── llm/
│   ├── notify/
│   ├── publishers/
│   ├── dashboard/
│   └── static/
├── tests/
├── docs/
├── requirements.txt
└── run.sh
```

## 5. 常见问题

### Q: Celery Worker 启动失败

```bash
# 检查 Redis 是否运行
redis-cli ping

# 查看 Worker 日志
cat celery_worker.log

# 手动启动 Worker 看报错
celery -A hydraai.celery_app worker --loglevel=info
```

### Q: 公众号发布失败

- 确认公众号是**已认证的服务号**（订阅号没有发布 API 权限）
- 确认服务器 IP 已加入公众号的 IP 白名单
- 确认 AppID 和 AppSecret 正确

### Q: Server酱 通知收不到

- 确认已关注「方糖」公众号
- 确认 SendKey 正确
- 测试推送：`curl -X POST "https://sctapi.ftqq.com/你的Key.send" -d "title=test&desp=hello"`

### Q: MiMo API 调用失败

- 确认 API Key 正确
- 确认 API Base URL 正确
- 检查 Token 额度是否用完

### Q: 手机打开审批页面很慢

- 确认服务器防火墙开放了 8000 端口
- 如果是云服务器，在安全组中添加 8000 端口规则
- 建议使用 Nginx 反代 + HTTPS（可选）

## 6. 进程管理（生产环境）

如果需要让服务在后台持续运行，推荐使用 systemd：

```bash
# 创建 systemd 服务文件
sudo tee /etc/systemd/system/hydraai.service << 'EOF'
[Unit]
Description=HydraAI FastAPI Server
After=network.target redis.service

[Service]
Type=simple
User=root
WorkingDirectory=/opt/HydraAI
ExecStart=/opt/HydraAI/.venv/bin/uvicorn hydraai.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable hydraai
sudo systemctl start hydraai
```

## 7. 更新部署

```bash
cd /opt/HydraAI
git pull origin main
source .venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart hydraai
# 重启 Celery
pkill -f "celery.*hydraai"
celery -A hydraai.celery_app worker --loglevel=info --detach --logfile=celery_worker.log
celery -A hydraai.celery_app beat --loglevel=info --detach --logfile=celery_beat.log
```
