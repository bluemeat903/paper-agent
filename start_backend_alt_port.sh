#!/bin/bash

# Paper Agent 后端启动脚本 - 使用备用端口
# 当6666端口被占用时使用

set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Paper Agent 后端启动（备用端口）${NC}"
echo -e "${GREEN}========================================${NC}"

# 尝试几个备用端口
PORTS=(6667 6668 7777 8888 9999)
SELECTED_PORT=""

for port in "${PORTS[@]}"; do
    if ! ss -tln 2>/dev/null | grep -q ":$port " ; then
        SELECTED_PORT=$port
        break
    fi
done

if [ -z "$SELECTED_PORT" ]; then
    echo -e "${RED}错误: 所有备用端口都被占用${NC}"
    echo -e "${YELLOW}请手动指定端口或释放以下端口之一: ${PORTS[*]}${NC}"
    exit 1
fi

echo -e "${YELLOW}端口6666被占用，使用备用端口: $SELECTED_PORT${NC}"
echo ""

if [ ! -d "backend" ]; then
    echo -e "${RED}错误: 未找到backend目录${NC}"
    exit 1
fi

cd backend

if [ -d "venv" ]; then
    echo -e "${GREEN}激活虚拟环境...${NC}"
    source venv/bin/activate
fi

mkdir -p logs

echo -e "${GREEN}正在启动后端服务...${NC}"
echo -e "${YELLOW}服务器地址: http://10.176.42.41:$SELECTED_PORT${NC}"
echo -e "${YELLOW}API文档: http://10.176.42.41:$SELECTED_PORT/docs${NC}"
echo -e "${YELLOW}健康检查: http://10.176.42.41:$SELECTED_PORT/health${NC}"
echo ""
echo -e "${RED}重要: 请更新前端配置中的端口号为 $SELECTED_PORT${NC}"
echo -e "${YELLOW}按 Ctrl+C 停止服务器${NC}"
echo -e "${GREEN}========================================${NC}"

if command -v uvicorn &> /dev/null; then
    uvicorn app:app --host 0.0.0.0 --port $SELECTED_PORT --reload
else
    python3 -c "
import sys
sys.path.insert(0, '.')
from app import app
import uvicorn
uvicorn.run(app, host='0.0.0.0', port=$SELECTED_PORT)
"
fi
