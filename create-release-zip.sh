#!/bin/bash
# Paper Agent v4.0 - 创建发布包（不含依赖）

set -e

PROJECT_NAME="paper-agent-v4.0"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
ZIP_NAME="${PROJECT_NAME}_${TIMESTAMP}.zip"

echo "=========================================="
echo "Paper Agent v4.0 - 创建发布包"
echo "=========================================="
echo ""

# 创建临时目录
TEMP_DIR=$(mktemp -d)
PROJECT_DIR="$TEMP_DIR/$PROJECT_NAME"
mkdir -p "$PROJECT_DIR"

echo "📦 [1/4] 复制项目文件..."

# 复制后端文件
mkdir -p "$PROJECT_DIR/backend"
rsync -av --progress \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='*.pyo' \
  --exclude='*.pyd' \
  --exclude='.pytest_cache' \
  --exclude='venv' \
  --exclude='env' \
  --exclude='.venv' \
  --exclude='*.db' \
  --exclude='*.db-journal' \
  --exclude='*.log' \
  --exclude='.mypy_cache' \
  --exclude='.ruff_cache' \
  backend/ "$PROJECT_DIR/backend/"

# 复制前端文件（如果存在）
if [ -d "frontend" ]; then
    mkdir -p "$PROJECT_DIR/frontend"
    rsync -av --progress \
      --exclude='node_modules' \
      --exclude='.next' \
      --exclude='build' \
      --exclude='dist' \
      --exclude='.cache' \
      --exclude='*.log' \
      frontend/ "$PROJECT_DIR/frontend/"
fi

# 复制根目录文件
echo "📋 [2/4] 复制文档和脚本..."
cp -v README.md "$PROJECT_DIR/" 2>/dev/null || echo "README.md not found, skipping"
cp -v UPGRADE_GUIDE_V4.md "$PROJECT_DIR/"
cp -v V4_COMPLETION_CHECKLIST.md "$PROJECT_DIR/"
cp -v FINAL_SUMMARY_V4.md "$PROJECT_DIR/"
cp -v start-server.sh "$PROJECT_DIR/"
cp -v stop-server.sh "$PROJECT_DIR/"
cp -v verify-v4.sh "$PROJECT_DIR/"
cp -v .gitignore "$PROJECT_DIR/" 2>/dev/null || echo ".gitignore not found, skipping"

# 创建环境变量示例
echo "🔧 [3/4] 创建环境变量示例..."
if [ -f "backend/.env.example" ]; then
    cp -v backend/.env.example "$PROJECT_DIR/backend/"
else
    cat > "$PROJECT_DIR/backend/.env.example" << 'ENVEOF'
# GLM API Configuration
GLM_API_KEY=your_glm_api_key_here
GLM_MODEL=glm-4-flash

# JWT Secret (CHANGE IN PRODUCTION!)
JWT_SECRET=your-super-secret-jwt-key-change-in-production

# Admin Token (CHANGE IN PRODUCTION!)
ADMIN_TOKEN=your-admin-token-change-in-production

# Writer Configuration
WRITER_MAX_CONTEXT_CHARS=6000

# Timezone
TZ=America/New_York
ENVEOF
fi

# 创建 logs 目录
mkdir -p "$PROJECT_DIR/logs"
echo "日志文件将存储在此目录" > "$PROJECT_DIR/logs/README.txt"

# 创建 .pids 目录
mkdir -p "$PROJECT_DIR/.pids"
echo "进程PID文件将存储在此目录" > "$PROJECT_DIR/.pids/README.txt"

# 创建 README 说明
cat > "$PROJECT_DIR/INSTALLATION.md" << 'INSTEOF'
# Paper Agent v4.0 安装指南

## 快速开始

### 1. 安装后端依赖

```bash
cd backend
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，设置以下必需变量：
# - GLM_API_KEY: 你的智谱AI API密钥
# - JWT_SECRET: JWT签名密钥（生产环境必须修改）
# - ADMIN_TOKEN: 管理员令牌（生产环境必须修改）
```

### 3. 初始化数据库

```bash
python3 db_init.py
```

### 4. 启动服务

```bash
cd ..
./start-server.sh
```

### 5. 访问服务

- API文档: http://localhost:8000/docs
- 健康检查: http://localhost:8000/health

## 详细文档

- **UPGRADE_GUIDE_V4.md** - 完整升级指南（504行）
- **V4_COMPLETION_CHECKLIST.md** - 功能完成清单
- **FINAL_SUMMARY_V4.md** - 最终实现总结

## 测试

```bash
cd backend
pytest tests/ -v
```

## 环境要求

- Python 3.8+
- pip
- SQLite 3.9+（支持FTS5）

## 可选：前端开发

如果需要开发前端：

```bash
cd frontend
npm install
npm run dev
```

访问: http://localhost:3000

---

Paper Agent v4.0
生成时间: $(date +%Y-%m-%d)
INSTEOF

echo "📦 [4/4] 创建ZIP压缩包..."

# 进入临时目录创建zip
cd "$TEMP_DIR"
zip -r "$ZIP_NAME" "$PROJECT_NAME" -x "*.DS_Store" -x "__MACOSX/*"

# 移动到原目录
mv "$ZIP_NAME" /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent/

# 清理临时目录
cd /datacenter/ALEX_undergraduate/workspaces/hanszhao/paper-agent
rm -rf "$TEMP_DIR"

# 获取文件大小
SIZE=$(du -h "$ZIP_NAME" | cut -f1)

echo ""
echo "=========================================="
echo "✅ 打包完成！"
echo "=========================================="
echo ""
echo "文件名: $ZIP_NAME"
echo "大小: $SIZE"
echo "位置: $(pwd)/$ZIP_NAME"
echo ""
echo "包含内容："
echo "  ✓ 后端源代码（backend/）"
echo "  ✓ 前端源代码（frontend/）"
echo "  ✓ 文档（*.md）"
echo "  ✓ 启动脚本（*.sh）"
echo "  ✓ 测试文件（backend/tests/）"
echo "  ✓ 环境变量示例（.env.example）"
echo "  ✓ 安装指南（INSTALLATION.md）"
echo ""
echo "已排除："
echo "  ✗ node_modules/"
echo "  ✗ venv/, .venv/"
echo "  ✗ __pycache__/"
echo "  ✗ *.db（数据库文件）"
echo "  ✗ *.log（日志文件）"
echo ""
echo "=========================================="
