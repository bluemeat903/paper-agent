# 部署配置说明

## 服务器信息

- **服务器地址**: http://10.176.42.41/
- **后端端口**: 6666
- **前端端口**: 8080

## 后端启动

### 方式1: 使用Python直接运行（推荐）

```bash
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend
python3 app.py
```

### 方式2: 使用Uvicorn（指定端口）

```bash
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend
uvicorn app:app --host 0.0.0.0 --port 6666 --reload
```

### 方式3: 后台运行

```bash
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend
nohup python3 app.py > logs/app.log 2>&1 &
echo $! > .paper-agent.pid
```

查看后台进程：
```bash
ps aux | grep "python.*app.py"
```

停止后台进程：
```bash
if [ -f .paper-agent.pid ]; then
    kill $(cat .paper-agent.pid)
    rm .paper-agent.pid
fi
```

## 验证部署

### 1. 健康检查

```bash
curl http://10.176.42.41:6666/health
```

预期响应：
```json
{
  "status": "healthy",
  "version": "3.0.0",
  "timestamp": "2025-10-22T...",
  "daily_cache": {
    "last_cache_run": null,
    "last_cache_count": 0,
    "last_score_run": null,
    "last_score_count": 0
  }
}
```

### 2. 查看API文档

浏览器访问：`http://10.176.42.41:6666/docs`

### 3. 测试评分API

```bash
curl -X POST http://10.176.42.41:6666/api/web/score/simple \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Paper",
    "abstract": "This is a test abstract."
  }'
```

## 前端集成

### React示例

```jsx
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

### Vue示例

```vue
<script>
export default {
  data() {
    return {
      apiBaseUrl: 'http://10.176.42.41:6666'
    }
  },
  methods: {
    async scorePaper(title, abstract) {
      const response = await fetch(`${this.apiBaseUrl}/api/web/score/simple`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ title, abstract })
      });
      return await response.json();
    }
  }
}
</script>
```

### Axios配置

```javascript
import axios from 'axios';

const api = axios.create({
  baseURL: 'http://10.176.42.41:6666',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json'
  }
});

// 使用示例
async function scorePaper(title, abstract) {
  const response = await api.post('/api/web/score/simple', {
    title,
    abstract
  });
  return response.data;
}
```

## CORS配置

后端已配置允许以下来源：
- `http://localhost:3000`
- `http://localhost:3001`
- `http://localhost:8080`
- `http://10.176.42.41:3000`
- `http://10.176.42.41:6666`
- `http://10.176.42.41:8000`
- `http://10.176.42.41:8080`
- `http://10.176.42.41`

如需添加其他来源，编辑 `backend/settings.py`:

```python
cors_origins: list[str] = [
    # 添加你的前端地址
    "http://your-frontend-url:port",
    ...
]
```

## API端点

### 基础URL
`http://10.176.42.41:6666`

### 主要端点

#### 1. 健康检查
```
GET http://10.176.42.41:6666/health
```

#### 2. API文档
```
GET http://10.176.42.41:6666/docs
```

#### 3. 评分单篇论文
```
POST http://10.176.42.41:6666/api/web/score/simple
```

#### 4. 获取缓存论文
```
GET http://10.176.42.41:6666/api/web/score/cached-papers
```

#### 5. 获取高分论文
```
GET http://10.176.42.41:6666/api/web/score/top-scored
```

#### 6. 获取统计信息
```
GET http://10.176.42.41:6666/api/web/score/stats
```

## 环境变量

确保 `.env` 文件包含必要的配置：

```bash
# GLM API配置
GLM_API_KEY=your_api_key_here

# 数据库
DATABASE_URL=sqlite+aiosqlite:///./paper_agent.db

# 时区
TZ=America/New_York

# 可选：管理员令牌
ADMIN_TOKEN=your_admin_token_here

# 可选：JWT密钥
JWT_SECRET=your_jwt_secret_here
```

## 日志管理

### 查看实时日志

```bash
tail -f backend/logs/app.log
```

### 查看评分相关日志

```bash
tail -f backend/logs/app.log | grep -E "(score|cache)"
```

### 查看错误日志

```bash
grep ERROR backend/logs/app.log | tail -20
```

## 数据库管理

### 查看数据库位置

```bash
ls -lh paper_agent.db
```

### 备份数据库

```bash
cp paper_agent.db paper_agent.db.backup.$(date +%Y%m%d_%H%M%S)
```

### 清空数据库（谨慎！）

```bash
# 停止服务器
pkill -f "python.*app.py"

# 删除数据库
rm paper_agent.db

# 重启服务器（数据库会自动初始化）
cd backend && python3 app.py
```

## 性能优化

### 1. 使用Gunicorn（生产环境）

```bash
pip install gunicorn

gunicorn -w 4 -k uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:6666 \
  --timeout 120 \
  --access-logfile logs/access.log \
  --error-logfile logs/error.log \
  app:app
```

### 2. 使用Nginx反向代理

```nginx
upstream paper_agent {
    server 127.0.0.1:6666;
}

server {
    listen 80;
    server_name 10.176.42.41;

    location /api/ {
        proxy_pass http://paper_agent;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 300;
    }

    location /docs {
        proxy_pass http://paper_agent;
        proxy_set_header Host $host;
    }

    location /health {
        proxy_pass http://paper_agent;
        proxy_set_header Host $host;
    }

    # 前端静态文件
    location / {
        root /path/to/frontend/dist;
        try_files $uri $uri/ /index.html;
    }
}
```

## 监控和告警

### 1. 系统监控脚本

创建 `monitor.sh`:

```bash
#!/bin/bash

while true; do
    # 检查服务器健康
    response=$(curl -s http://10.176.42.41:6666/health)

    if [ $? -eq 0 ]; then
        echo "[$(date)] ✓ 服务器运行正常"
    else
        echo "[$(date)] ✗ 服务器无响应！发送告警..."
        # 这里可以添加告警逻辑（邮件、微信等）
    fi

    sleep 60  # 每分钟检查一次
done
```

### 2. 定时任务监控

检查定时任务是否正常运行：

```bash
curl -s http://10.176.42.41:6666/api/web/score/stats | jq
```

## 故障排查

### 问题1: 端口被占用

```bash
# 查看6666端口占用
lsof -i :6666

# 或使用netstat
netstat -tlnp | grep 6666

# 杀死占用进程
kill -9 <PID>
```

### 问题2: CORS错误

检查并更新 `backend/settings.py` 中的 `cors_origins` 配置。

### 问题3: 数据库锁定

```bash
# 关闭所有进程
pkill -f "python.*app.py"

# 删除锁文件
rm paper_agent.db-journal

# 重启服务器
```

### 问题4: GLM API调用失败

```bash
# 检查API密钥
grep GLM_API_KEY .env

# 测试API连接
curl -H "Authorization: Bearer your_key" \
  https://open.bigmodel.cn/api/paas/v4/chat/completions
```

## 自动启动（Systemd）

创建服务文件 `/etc/systemd/system/paper-agent.service`:

```ini
[Unit]
Description=Paper Agent Backend Service
After=network.target

[Service]
Type=simple
User=ALEX_undergraduate
WorkingDirectory=/datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend
ExecStart=/usr/bin/python3 app.py
Restart=always
RestartSec=10
StandardOutput=append:/datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend/logs/app.log
StandardError=append:/datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/backend/logs/error.log

[Install]
WantedBy=multi-user.target
```

启用和管理服务：

```bash
# 重新加载systemd配置
sudo systemctl daemon-reload

# 启动服务
sudo systemctl start paper-agent

# 设置开机自启
sudo systemctl enable paper-agent

# 查看状态
sudo systemctl status paper-agent

# 查看日志
sudo journalctl -u paper-agent -f
```

## 测试部署

运行测试脚本验证部署：

```bash
python3 test_cache_system.py
```

运行演示脚本：

```bash
python3 demo_web_score_api.py
```

## 安全建议

1. **使用HTTPS** - 配置SSL证书
2. **限制访问** - 使用防火墙规则
3. **API认证** - 实现Token认证
4. **速率限制** - 已内置，可在settings.py调整
5. **日志审计** - 定期检查访问日志

## 备份策略

### 自动备份脚本

创建 `backup.sh`:

```bash
#!/bin/bash
BACKUP_DIR="/path/to/backups"
DATE=$(date +%Y%m%d_%H%M%S)

# 备份数据库
cp paper_agent.db "$BACKUP_DIR/paper_agent_$DATE.db"

# 删除30天前的备份
find $BACKUP_DIR -name "paper_agent_*.db" -mtime +30 -delete

echo "Backup completed: paper_agent_$DATE.db"
```

添加到crontab（每天凌晨3点备份）：

```bash
0 3 * * * /path/to/backup.sh
```

## 联系和支持

如有问题，请查看：
- 完整文档：`CACHE_SYSTEM_README.md`
- 快速开始：`QUICK_START.md`
- 实现总结：`IMPLEMENTATION_SUMMARY.md`
