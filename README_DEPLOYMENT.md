# Paper Agent 部署指南

## 📋 系统信息

- **服务器**: http://10.176.42.41/
- **后端端口**: 6666
- **前端端口**: 8080
- **数据库**: SQLite
- **Python版本**: 3.11+

## 🚀 快速启动

### 1. 启动后端

#### 方式A: 使用启动脚本（推荐）

```bash
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent
./start_backend.sh
```

#### 方式B: 手动启动

```bash
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend
uvicorn app:app --host 0.0.0.0 --port 6666 --reload
```

#### 方式C: 后台运行

```bash
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend
nohup uvicorn app:app --host 0.0.0.0 --port 6666 > logs/app.log 2>&1 &
echo $! > .paper-agent.pid
```

### 2. 验证部署

```bash
# 健康检查
curl http://10.176.42.41:6666/health

# 查看API文档
# 浏览器访问: http://10.176.42.41:6666/docs
```

### 3. 测试功能

```bash
# 运行完整测试
python3 test_cache_system.py

# 运行API演示
python3 demo_web_score_api.py
```

## 📡 API端点

### 基础URL
```
http://10.176.42.41:6666
```

### 主要端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |
| `/docs` | GET | API文档 |
| `/api/web/score/simple` | POST | 评分单篇论文 |
| `/api/web/score/cached-papers` | GET | 获取缓存论文 |
| `/api/web/score/top-scored` | GET | 获取高分论文 |
| `/api/web/score/stats` | GET | 获取统计信息 |

### 使用示例

#### cURL

```bash
# 评分论文
curl -X POST http://10.176.42.41:6666/api/web/score/simple \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Attention Is All You Need",
    "abstract": "The dominant sequence transduction models..."
  }'

# 获取高分论文
curl "http://10.176.42.41:6666/api/web/score/top-scored?days=7&limit=10"

# 获取统计信息
curl http://10.176.42.41:6666/api/web/score/stats
```

#### Python

```python
import httpx
import asyncio

async def score_paper():
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://10.176.42.41:6666/api/web/score/simple",
            json={
                "title": "Your Paper Title",
                "abstract": "Your paper abstract..."
            }
        )
        return response.json()

result = asyncio.run(score_paper())
print(f"Score: {result['weighted_score']}/100")
```

#### JavaScript

```javascript
const API_BASE_URL = 'http://10.176.42.41:6666';

async function scorePaper(title, abstract) {
  const response = await fetch(`${API_BASE_URL}/api/web/score/simple`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ title, abstract })
  });
  return await response.json();
}
```

## 🔧 配置

### 环境变量

确保 `backend/.env` 文件包含以下配置：

```bash
# 必需
GLM_API_KEY=your_api_key_here

# 可选
DATABASE_URL=sqlite+aiosqlite:///./paper_agent.db
TZ=America/New_York
ADMIN_TOKEN=your_admin_token
JWT_SECRET=your_jwt_secret
```

### CORS配置

已配置允许以下来源访问：
- http://localhost:8080
- http://10.176.42.41:8080
- http://10.176.42.41:6666
- http://10.176.42.41

如需添加其他来源，编辑 `backend/settings.py`。

## 🤖 自动化任务

系统自动运行以下任务：

### 每2小时
- 自动评分最新论文（cs.AI, cs.LG）

### 每天凌晨2点
- 获取当天最新论文
- 缓存到数据库
- 评分部分论文

## 📊 监控

### 查看日志

```bash
# 实时日志
tail -f backend/logs/app.log

# 评分日志
tail -f backend/logs/app.log | grep -E "(score|cache)"

# 错误日志
grep ERROR backend/logs/app.log | tail -20
```

### 查看进程

```bash
# 查看运行中的进程
ps aux | grep "python.*app.py"

# 查看端口占用
lsof -i :6666
```

### 停止服务

```bash
# 如果使用后台运行
kill $(cat backend/.paper-agent.pid)
rm backend/.paper-agent.pid

# 或直接杀进程
pkill -f "python.*app.py"
```

## 🛠️ 故障排查

### 问题1: 端口被占用

```bash
# 查看占用进程
lsof -i :6666

# 杀死进程
kill -9 $(lsof -ti:6666)
```

### 问题2: CORS错误

检查前端URL是否在 `backend/settings.py` 的 `cors_origins` 列表中。

### 问题3: 评分失败

```bash
# 检查API密钥
grep GLM_API_KEY backend/.env

# 查看详细错误
grep "ERROR.*score" backend/logs/app.log | tail -10
```

### 问题4: 数据库问题

```bash
# 备份数据库
cp paper_agent.db paper_agent.db.backup

# 重新初始化（谨慎！）
rm paper_agent.db
# 重启服务器
```

## 📁 目录结构

```
paper-agent/
├── backend/
│   ├── app.py                    # 主应用
│   ├── db.py                     # 数据库配置
│   ├── models.py                 # 数据模型（含DailyPaperCache）
│   ├── settings.py               # 配置文件
│   ├── routes/
│   │   └── web_score.py         # 网站评分API
│   ├── services/
│   │   ├── simple_score.py      # 简单评分模块
│   │   ├── daily_cache.py       # 每日缓存服务
│   │   └── background_tasks.py  # 定时任务
│   └── logs/                     # 日志目录
├── test_cache_system.py          # 测试脚本
├── demo_web_score_api.py         # 演示脚本
├── start_backend.sh              # 启动脚本
├── DEPLOYMENT_CONFIG.md          # 部署配置文档
├── 前端集成示例.md                # 前端集成示例
└── README_DEPLOYMENT.md          # 本文档
```

## 📖 相关文档

1. **DEPLOYMENT_CONFIG.md** - 详细部署配置
2. **前端集成示例.md** - React/Vue/JS集成示例
3. **CACHE_SYSTEM_README.md** - 系统完整文档
4. **QUICK_START.md** - 快速开始指南
5. **新功能说明.md** - 新功能介绍

## 🔐 安全建议

1. **修改默认令牌**
   ```bash
   # 在.env中设置强密码
   ADMIN_TOKEN=your_strong_admin_token
   JWT_SECRET=your_strong_jwt_secret
   ```

2. **使用HTTPS**（生产环境）
   - 配置Nginx反向代理
   - 申请SSL证书

3. **限制访问**
   - 配置防火墙规则
   - 使用VPN或内网访问

4. **定期备份**
   ```bash
   # 备份数据库
   cp paper_agent.db backups/paper_agent_$(date +%Y%m%d).db
   ```

## 📈 性能优化

### 使用Gunicorn（生产环境）

```bash
pip install gunicorn

gunicorn -w 4 -k uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:6666 \
  --timeout 120 \
  --access-logfile logs/access.log \
  --error-logfile logs/error.log \
  app:app
```

### 使用Systemd自动启动

创建服务文件 `/etc/systemd/system/paper-agent.service`:

```ini
[Unit]
Description=Paper Agent Backend
After=network.target

[Service]
Type=simple
User=ALEX_undergraduate
WorkingDirectory=/datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend
ExecStart=/usr/bin/python3 app.py
Restart=always

[Install]
WantedBy=multi-user.target
```

启用服务：
```bash
sudo systemctl enable paper-agent
sudo systemctl start paper-agent
sudo systemctl status paper-agent
```

## 🧪 开发和测试

### 开发模式

```bash
# 使用--reload实时重载
uvicorn app:app --host 0.0.0.0 --port 6666 --reload
```

### 运行测试

```bash
# 完整测试
python3 test_cache_system.py

# API演示
python3 demo_web_score_api.py
```

### 查看覆盖率

```bash
# 安装pytest-cov
pip install pytest-cov

# 运行测试并查看覆盖率
pytest --cov=backend backend/tests/
```

## 📞 获取支持

### 检查清单

遇到问题时，请按顺序检查：

1. ✅ 服务器是否运行？
   ```bash
   curl http://10.176.42.41:6666/health
   ```

2. ✅ 环境变量是否配置？
   ```bash
   grep GLM_API_KEY backend/.env
   ```

3. ✅ 端口是否正确？
   ```bash
   lsof -i :6666
   ```

4. ✅ 日志有无错误？
   ```bash
   tail -f backend/logs/app.log
   ```

### 常用命令速查

```bash
# 启动服务器
./start_backend.sh

# 查看健康状态
curl http://10.176.42.41:6666/health

# 查看日志
tail -f backend/logs/app.log

# 停止服务器
pkill -f "python.*app.py"

# 运行测试
python3 test_cache_system.py

# 查看API文档
# 浏览器访问: http://10.176.42.41:6666/docs
```

## ✨ 总结

- ✅ 后端运行在 http://10.176.42.41:6666
- ✅ 前端运行在 http://10.176.42.41:8080
- ✅ 完整的RESTful API
- ✅ 自动化缓存和评分
- ✅ 详细的文档和示例
- ✅ 完善的错误处理

开始使用：
1. 运行 `./start_backend.sh` 启动后端
2. 访问 `http://10.176.42.41:6666/docs` 查看API文档
3. 参考 `前端集成示例.md` 集成到前端

---

**更新时间**: 2025-10-22
**适用版本**: Paper Agent v3.0+
