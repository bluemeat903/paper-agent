#!/bin/bash

# Paper Agent 后端启动脚本
# 在2222端口启动后端服务

set -e

# 颜色定义
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Paper Agent 后端启动脚本${NC}"
echo -e "${GREEN}========================================${NC}"

# 检查是否在正确的目录
if [ ! -d "backend" ]; then
    echo -e "${RED}错误: 未找到backend目录${NC}"
    echo -e "${YELLOW}请在项目根目录运行此脚本${NC}"
    exit 1
fi

# 检查Python3
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}错误: 未找到python3${NC}"
    exit 1
fi

# 检查.env文件
if [ ! -f "backend/.env" ] && [ ! -f ".env" ]; then
    echo -e "${YELLOW}警告: 未找到.env文件${NC}"
    echo -e "${YELLOW}请确保已配置GLM_API_KEY${NC}"
fi

# 检查端口2222是否被占用
if lsof -Pi :2222 -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo -e "${RED}错误: 端口2222已被占用${NC}"
    echo -e "${YELLOW}占用进程:${NC}"
    lsof -i :2222
    echo ""
    read -p "是否要杀死占用进程？(y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        PID=$(lsof -ti:2222)
        kill -9 $PID
        echo -e "${GREEN}已杀死进程 $PID${NC}"
    else
        exit 1
    fi
fi

# 进入backend目录
cd backend

# 检查虚拟环境
if [ -d "venv" ]; then
    echo -e "${GREEN}检测到虚拟环境，正在激活...${NC}"
    source venv/bin/activate
fi

# 创建logs目录
mkdir -p logs

echo -e "${GREEN}正在启动后端服务...${NC}"
echo -e "${YELLOW}服务器地址: http://10.176.42.41:2222${NC}"
echo -e "${YELLOW}API文档: http://10.176.42.41:2222/docs${NC}"
echo -e "${YELLOW}健康检查: http://10.176.42.41:2222/health${NC}"
echo ""
echo -e "${YELLOW}按 Ctrl+C 停止服务器${NC}"
echo -e "${GREEN}========================================${NC}"

# 启动服务器（uvicorn）
if command -v uvicorn &> /dev/null; then
    uvicorn app:app --host 0.0.0.0 --port 2222 --reload
else
    # 如果没有uvicorn，使用python直接运行
    echo -e "${YELLOW}未找到uvicorn，使用python直接运行${NC}"
    python3 -c "
import sys
sys.path.insert(0, '.')
from app import app
import uvicorn
uvicorn.run(app, host='0.0.0.0', port=2222)
"
fi
