#!/bin/bash
# 一键启动演示模式
# 启动 API 服务和 Web 界面

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PYTHON_SRC_DIR="$PROJECT_DIR/src/python"
WEB_DIR="$PROJECT_DIR/web"
DATA_DIR="$PROJECT_DIR/data"
CLI_DIR="$PROJECT_DIR/src/cli"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  症状-药物因果图谱 演示模式启动脚本${NC}"
echo -e "${BLUE}========================================${NC}"

# 检查 Python 环境
if ! command -v python3 &> /dev/null && ! command -v python &> /dev/null; then
    echo -e "${RED}错误: 未找到 Python${NC}"
    exit 1
fi

PYTHON_CMD=${PYTHON_CMD:-python3}

# 检查 Node.js 环境
if ! command -v node &> /dev/null; then
    echo -e "${RED}错误: 未找到 Node.js${NC}"
    exit 1
fi

# 生成演示数据
echo -e "\n${YELLOW}[1/4] 生成演示数据...${NC}"
"$PYTHON_CMD" "$SCRIPT_DIR/generate_demo_data.py"

# 安装 Python 依赖（如需要）
if [ ! -f "$PYTHON_SRC_DIR/venv/bin/activate" ] && [ ! -d "$PYTHON_SRC_DIR/__pycache__" ]; then
    echo -e "\n${YELLOW}[2/4] 检查 Python 依赖...${NC}"
    if [ -f "$PYTHON_SRC_DIR/requirements.txt" ]; then
        # 检查是否已安装
        if ! "$PYTHON_CMD" -c "import fastapi" 2>/dev/null; then
            echo "安装 Python 依赖..."
            cd "$PYTHON_SRC_DIR"
            "$PYTHON_CMD" -m pip install -r requirements.txt --quiet
            cd - > /dev/null
        fi
    fi
fi

# 编译 TypeScript CLI（如需要）
echo -e "\n${YELLOW}[3/4] 检查 CLI 工具...${NC}"
if [ -f "$CLI_DIR/package.json" ]; then
    if [ ! -d "$CLI_DIR/node_modules" ]; then
        echo "安装 Node.js 依赖..."
        cd "$CLI_DIR"
        npm install --silent
        cd - > /dev/null
    fi
    if [ -d "$CLI_DIR/src" ]; then
        echo "编译 TypeScript CLI..."
        cd "$CLI_DIR"
        npm run build 2>/dev/null || npx tsc
        cd - > /dev/null
    fi
fi

# 启动 API 服务
echo -e "\n${YELLOW}[4/4] 启动 API 服务...${NC}"
echo -e "${GREEN}API 服务将在 http://localhost:8000 启动${NC}"
echo -e "${GREEN}Web 界面将在 http://localhost:8000/web 访问${NC}"
echo -e "${YELLOW}按 Ctrl+C 停止服务${NC}\n"

# 后台启动 API 服务
cd "$PYTHON_SRC_DIR"
"$PYTHON_CMD" api_server.py &
API_PID=$!

# 等待服务启动
sleep 3

# 检查服务是否启动成功
if kill -0 $API_PID 2>/dev/null; then
    echo -e "${GREEN}✓ API 服务已启动 (PID: $API_PID)${NC}"

    # 尝试打开浏览器
    if command -v open &> /dev/null; then
        echo "打开浏览器..."
        open "http://localhost:8000/web"
    elif command -v xdg-open &> /dev/null; then
        xdg-open "http://localhost:8000/web"
    fi

    echo -e "\n${BLUE}========================================${NC}"
    echo -e "${GREEN}演示环境已就绪！${NC}"
    echo -e "${BLUE}========================================${NC}"
    echo -e "API 文档: http://localhost:8000/docs"
    echo -e "Web 界面: http://localhost:8000/web"
    echo -e "信号列表: http://localhost:8000/web/signals.html"
    echo -e "\n"

    # 等待用户中断
    wait $API_PID
else
    echo -e "${RED}✗ API 服务启动失败${NC}"
    exit 1
fi