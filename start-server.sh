#!/bin/bash
# Paper Agent v4.0 - One-Click Startup Script

set -e  # Exit on error

BACKEND_DIR="backend"
FRONTEND_DIR="frontend"
BACKEND_PORT=2222
FRONTEND_PORT=8080

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "=========================================="
echo "Paper Agent v4.0 - One-Click Startup"
echo "=========================================="
echo ""

# Function to check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to check if port is in use
port_in_use() {
    lsof -ti:$1 >/dev/null 2>&1
}

# 1. Check dependencies
echo "📦 [1/6] Checking dependencies..."

if ! command_exists python3; then
    echo -e "${RED}❌ Python 3 not found. Please install Python 3.8+${NC}"
    exit 1
fi

if ! command_exists pip; then
    echo -e "${RED}❌ pip not found. Please install pip${NC}"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2 | cut -d'.' -f1,2)
echo "   ✓ Python 3 found (version: $PYTHON_VERSION)"

# 2. Setup backend
echo ""
echo "🔧 [2/6] Setting up backend..."

cd "$BACKEND_DIR"

# Check if virtual environment should be used
if [ -d "venv" ]; then
    echo "   ℹ Using existing virtual environment"
    source venv/bin/activate
fi

# Install/update dependencies
echo "   Installing Python dependencies..."
pip install -q -r requirements.txt
if [ $? -eq 0 ]; then
    echo "   ✓ Backend dependencies installed"
else
    echo -e "${RED}❌ Failed to install backend dependencies${NC}"
    exit 1
fi

# 3. Validate environment variables
echo ""
echo "🔐 [3/6] Validating environment..."

if [ ! -f ".env" ]; then
    echo -e "${YELLOW}⚠ .env file not found. Creating from example...${NC}"
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo -e "${YELLOW}⚠ Please edit backend/.env and add your API keys!${NC}"
    else
        echo -e "${RED}❌ .env.example not found. Please create .env manually${NC}"
        exit 1
    fi
fi

# Check critical environment variables
if ! grep -q "GLM_API_KEY=" .env || grep -q "GLM_API_KEY=$" .env; then
    echo -e "${YELLOW}⚠ GLM_API_KEY not set in .env${NC}"
    echo -e "${YELLOW}⚠ Scoring functionality will not work without API key${NC}"
fi

if ! grep -q "JWT_SECRET=" .env || grep -q "JWT_SECRET=your-super-secret" .env; then
    echo -e "${YELLOW}⚠ JWT_SECRET using default value (not secure for production)${NC}"
fi

echo "   ✓ Environment validated"

# 4. Initialize database
echo ""
echo "🗄️  [4/6] Initializing database..."

if [ -f "paper_agent.db" ]; then
    echo "   ℹ Database already exists, skipping initialization"
else
    python3 db_init.py
    if [ $? -eq 0 ]; then
        echo "   ✓ Database initialized"
    else
        echo -e "${RED}❌ Database initialization failed${NC}"
        exit 1
    fi
fi

# 5. Start backend
echo ""
echo "🚀 [5/6] Starting backend server..."

# Check if backend is already running
if port_in_use $BACKEND_PORT; then
    echo -e "${YELLOW}⚠ Port $BACKEND_PORT already in use${NC}"
    echo "   Stopping existing process..."
    lsof -ti:$BACKEND_PORT | xargs kill -9 2>/dev/null || true
    sleep 2
fi

# Start backend in background
nohup uvicorn app:app --host 0.0.0.0 --port $BACKEND_PORT > ../logs/backend.log 2>&1 &
BACKEND_PID=$!

echo "   Backend PID: $BACKEND_PID"
echo "   Waiting for backend to start..."
sleep 3

# Health check
for i in {1..10}; do
    if curl -s http://localhost:$BACKEND_PORT/health > /dev/null; then
        echo -e "   ${GREEN}✓ Backend started successfully${NC}"
        echo "   API: http://localhost:$BACKEND_PORT"
        echo "   Docs: http://localhost:$BACKEND_PORT/docs"
        break
    fi
    if [ $i -eq 10 ]; then
        echo -e "${RED}❌ Backend failed to start (health check timeout)${NC}"
        echo "   Check logs/backend.log for details"
        exit 1
    fi
    sleep 1
done

cd ..

# 6. Start frontend (optional)
echo ""
echo "🌐 [6/6] Starting frontend..."

if [ -d "$FRONTEND_DIR" ]; then
    cd "$FRONTEND_DIR"
    
    if [ -f "package.json" ]; then
        # Check if node_modules exists
        if [ ! -d "node_modules" ]; then
            echo "   Installing frontend dependencies (this may take a while)..."
            npm install
        fi
        
        # Check if frontend is already running
        if port_in_use $FRONTEND_PORT; then
            echo -e "${YELLOW}⚠ Port $FRONTEND_PORT already in use${NC}"
            echo "   Stopping existing process..."
            lsof -ti:$FRONTEND_PORT | xargs kill -9 2>/dev/null || true
            sleep 2
        fi
        
        # Start frontend in background
        echo "   Starting frontend development server..."
        nohup npm run dev > ../logs/frontend.log 2>&1 &
        FRONTEND_PID=$!
        
        echo "   Frontend PID: $FRONTEND_PID"
        echo -e "   ${GREEN}✓ Frontend started${NC}"
        echo "   URL: http://localhost:$FRONTEND_PORT"
    else
        echo -e "${YELLOW}⚠ Frontend package.json not found${NC}"
    fi
    
    cd ..
else
    echo -e "${YELLOW}⚠ Frontend directory not found, skipping${NC}"
fi

# Summary
echo ""
echo "=========================================="
echo -e "${GREEN}✅ Paper Agent v4.0 is running!${NC}"
echo "=========================================="
echo ""
echo "Services:"
echo "  • Backend API:  http://localhost:$BACKEND_PORT"
echo "  • API Docs:     http://localhost:$BACKEND_PORT/docs"
if [ -d "$FRONTEND_DIR" ] && [ -f "$FRONTEND_DIR/package.json" ]; then
    echo "  • Frontend:     http://localhost:$FRONTEND_PORT"
fi
echo ""
echo "Logs:"
echo "  • Backend:  logs/backend.log"
if [ -d "$FRONTEND_DIR" ] && [ -f "$FRONTEND_DIR/package.json" ]; then
    echo "  • Frontend: logs/frontend.log"
fi
echo ""
echo "To stop services:"
echo "  • Backend:  kill $BACKEND_PID"
if [ -d "$FRONTEND_DIR" ] && [ -f "$FRONTEND_DIR/package.json" ]; then
    echo "  • Frontend: kill $FRONTEND_PID"
fi
echo ""
echo "Or run: ./stop-server.sh"
echo "=========================================="

# Save PIDs for stop script
mkdir -p .pids
echo $BACKEND_PID > .pids/backend.pid
if [ -n "$FRONTEND_PID" ]; then
    echo $FRONTEND_PID > .pids/frontend.pid
fi
