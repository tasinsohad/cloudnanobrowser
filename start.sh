#!/bin/bash

# Cloud Nano Browser 启动脚本
# Startup Script for Cloud Nano Browser

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印带颜色的消息
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 项目根目录
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$PROJECT_ROOT/backend"
FRONTEND_DIR="$PROJECT_ROOT/frontend"

# 检查 Python
check_python() {
    print_info "检查 Python 环境..."
    if command -v python3 &> /dev/null; then
        PYTHON_VERSION=$(python3 --version 2>&1)
        print_success "找到 Python: $PYTHON_VERSION"
        return 0
    else
        print_error "未找到 Python，请先安装 Python 3.9+"
        return 1
    fi
}

# 检查 Node.js
check_node() {
    print_info "检查 Node.js 环境..."
    if command -v node &> /dev/null; then
        NODE_VERSION=$(node --version 2>&1)
        print_success "找到 Node.js: $NODE_VERSION"
        return 0
    else
        print_warning "未找到 Node.js，仅启动后端服务"
        return 1
    fi
}

# 安装后端依赖
install_backend_deps() {
    print_info "安装后端依赖..."
    cd "$BACKEND_DIR"
    
    # 检查虚拟环境
    if [ ! -d "venv" ]; then
        print_info "创建 Python 虚拟环境..."
        python3 -m venv venv
    fi
    
    # 激活虚拟环境
    source venv/bin/activate
    
    # 安装依赖
    pip install -q -r requirements.txt
    print_success "后端依赖安装完成"
    
    # 安装 Playwright 浏览器
    print_info "安装 Playwright 浏览器..."
    npx playwright install chromium 2>/dev/null || python -m playwright install chromium
    print_success "Playwright 浏览器安装完成"
}

# 安装前端依赖
install_frontend_deps() {
    print_info "安装前端依赖..."
    cd "$FRONTEND_DIR"
    
    if [ ! -d "node_modules" ]; then
        npm install
        print_success "前端依赖安装完成"
    else
        print_success "前端依赖已存在"
    fi
}

# 启动后端服务
start_backend() {
    print_info "启动后端服务..."
    cd "$BACKEND_DIR"
    
    # 检查 .env 文件
    if [ ! -f ".env" ]; then
        print_warning "未找到 .env 文件，复制模板..."
        cp .env.example .env
        print_warning "请编辑 .env 文件配置 API Key"
    fi
    
    # 激活虚拟环境
    source venv/bin/activate
    
    # 启动服务
    print_success "后端服务启动中: http://localhost:8000"
    python main.py
}

# 启动前端服务
start_frontend() {
    print_info "启动前端服务..."
    cd "$FRONTEND_DIR"
    
    print_success "前端服务启动中: http://localhost:5173"
    npm run dev
}

# 停止服务
stop_services() {
    print_info "停止所有服务..."
    pkill -f "uvicorn" 2>/dev/null
    pkill -f "vite" 2>/dev/null
    pkill -f "node.*vite" 2>/dev/null
    print_success "服务已停止"
}

# 显示帮助信息
show_help() {
    echo ""
    echo "Cloud Nano Browser 启动脚本"
    echo ""
    echo "用法: $0 [命令]"
    echo ""
    echo "可用命令:"
    echo "  install     安装所有依赖"
    echo "  start       启动所有服务"
    echo "  backend     仅启动后端"
    echo "  frontend    仅启动前端"
    echo "  stop        停止所有服务"
    echo "  restart     重启所有服务"
    echo "  status      检查环境状态"
    echo "  help        显示帮助信息"
    echo ""
    echo "示例:"
    echo "  $0 install   # 首次安装依赖"
    echo "  $0 start     # 启动所有服务"
    echo ""
}

# 检查环境状态
check_status() {
    echo ""
    echo "=== Cloud Nano Browser 环境检查 ==="
    echo ""
    
    check_python
    echo ""
    
    if check_node; then
        echo ""
        echo "前端状态:"
        if [ -d "$FRONTEND_DIR/node_modules" ]; then
            print_success "依赖已安装"
        else
            print_warning "依赖未安装 (运行 ./start.sh install)"
        fi
    fi
    
    echo ""
    echo "后端状态:"
    if [ -d "$BACKEND_DIR/venv" ]; then
        print_success "虚拟环境已创建"
    else
        print_warning "虚拟环境未创建 (运行 ./start.sh install)"
    fi
    
    if [ -f "$BACKEND_DIR/.env" ]; then
        print_success ".env 配置文件已存在"
    else
        print_warning ".env 配置文件不存在"
    fi
    
    echo ""
}

# 主函数
main() {
    case "${1:-start}" in
        install)
            check_python || exit 1
            check_node
            install_backend_deps
            if check_node; then
                install_frontend_deps
            fi
            ;;
        start)
            check_python || exit 1
            check_node
            install_backend_deps
            if check_node; then
                install_frontend_deps
            fi
            
            # 启动后端
            start_backend &
            BACKEND_PID=$!
            
            # 等待后端启动
            sleep 3
            
            # 启动前端 (如果安装了)
            if check_node; then
                start_frontend
            else
                print_warning "未找到 Node.js，仅后端服务运行中"
                # 等待后端进程
                wait $BACKEND_PID
            fi
            ;;
        backend)
            check_python || exit 1
            install_backend_deps
            start_backend
            ;;
        frontend)
            if ! check_node; then
                print_error "未找到 Node.js，无法启动前端"
                exit 1
            fi
            install_frontend_deps
            start_frontend
            ;;
        stop)
            stop_services
            ;;
        restart)
            stop_services
            sleep 1
            $0 start
            ;;
        status)
            check_status
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            print_error "未知命令: $1"
            show_help
            exit 1
            ;;
    esac
}

main "$@"
