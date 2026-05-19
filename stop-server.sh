#!/bin/bash
# Paper Agent v4.0 - Stop Server Script

set -e

BACKEND_PORT=1111
FRONTEND_PORT=8080

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "=========================================="
echo "Paper Agent v4.0 - Stopping Services"
echo "=========================================="
echo ""

# Stop backend
echo "🛑 Stopping backend..."
if [ -f ".pids/backend.pid" ]; then
    BACKEND_PID=$(cat .pids/backend.pid)
    if kill -0 $BACKEND_PID 2>/dev/null; then
        kill $BACKEND_PID
        echo -e "   ${GREEN}✓ Backend stopped (PID: $BACKEND_PID)${NC}"
    else
        echo -e "   ${YELLOW}⚠ Backend process not running${NC}"
    fi
    rm .pids/backend.pid
else
    # Try to kill by port
    if lsof -ti:$BACKEND_PORT >/dev/null 2>&1; then
        lsof -ti:$BACKEND_PORT | xargs kill -9
        echo -e "   ${GREEN}✓ Backend stopped (port $BACKEND_PORT)${NC}"
    else
        echo -e "   ${YELLOW}⚠ Backend not running${NC}"
    fi
fi

# Stop frontend
echo ""
echo "🛑 Stopping frontend..."
if [ -f ".pids/frontend.pid" ]; then
    FRONTEND_PID=$(cat .pids/frontend.pid)
    if kill -0 $FRONTEND_PID 2>/dev/null; then
        kill $FRONTEND_PID
        echo -e "   ${GREEN}✓ Frontend stopped (PID: $FRONTEND_PID)${NC}"
    else
        echo -e "   ${YELLOW}⚠ Frontend process not running${NC}"
    fi
    rm .pids/frontend.pid
else
    # Try to kill by port
    if lsof -ti:$FRONTEND_PORT >/dev/null 2>&1; then
        lsof -ti:$FRONTEND_PORT | xargs kill -9
        echo -e "   ${GREEN}✓ Frontend stopped (port $FRONTEND_PORT)${NC}"
    else
        echo -e "   ${YELLOW}⚠ Frontend not running${NC}"
    fi
fi

# Cleanup
if [ -d ".pids" ]; then
    rmdir .pids 2>/dev/null || true
fi

echo ""
echo "=========================================="
echo -e "${GREEN}✅ All services stopped${NC}"
echo "=========================================="
