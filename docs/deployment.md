# HydraAI 部署指南

## 环境要求

- Python 3.11+
- MiMo API Key

无需 Redis、数据库或其他外部依赖。

## Mac / 本地部署

```bash
git clone https://github.com/Crush0321/HydraAI.git
cd HydraAI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env 填入 HYDRA_MIMO_API_KEY
./run.sh
```

打开 http://localhost:8000 即可使用。

## Ubuntu 服务器部署

```bash
git clone https://github.com/Crush0321/HydraAI.git
cd HydraAI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env   # 填入 HYDRA_MIMO_API_KEY
chmod +x run.sh
./run.sh
```

### 后台运行（systemd）

```bash
sudo tee /etc/systemd/system/hydraai.service << 'EOF'
[Unit]
Description=HydraAI
After=network.target

[Service]
WorkingDirectory=/opt/HydraAI
ExecStart=/opt/HydraAI/.venv/bin/uvicorn hydraai.main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable hydraai
sudo systemctl start hydraai
```

## 使用方法

1. 打开浏览器访问服务器地址:8000
2. 点击「▶️ 立即运行 Pipeline」
3. 等待抓取 + LLM 加工完成（约 1-2 分钟）
4. 查看生成的三个平台内容
5. 点「✅ 通过」确认
6. 复制内容到各平台发布

## 配置说明

| 变量 | 必填 | 说明 |
|------|------|------|
| `HYDRA_MIMO_API_KEY` | ✅ | MiMo 大模型 API Key |
| `HYDRA_MIMO_API_BASE` | ❌ | API 地址，默认小米官方 |
| `HYDRA_MIMO_MODEL` | ❌ | 模型名，默认 mimo-v2.5-pro |
| `HYDRA_DATA_DIR` | ❌ | 数据目录，默认 data/ |

## 数据文件

所有数据存储在 `data/` 目录下的 JSON 文件中：

- `data/event_cards.json` — 抓取的情报卡片
- `data/daily_content.json` — 生成的三平台内容

备份只需复制 `data/` 目录。

## 更新

```bash
cd /opt/HydraAI
git pull origin main
source .venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart hydraai
```

## 常见问题

**Q: 启动报错 "MIMO_API_KEY is empty"**
→ 检查 `.env` 文件中 `HYDRA_MIMO_API_KEY` 是否已填写

**Q: 爬虫抓取失败**
→ 检查网络连接，arXiv/GitHub/Product Hunt 需要能访问外网

**Q: 手机无法访问审批页面**
→ 确认服务器防火墙开放 8000 端口
